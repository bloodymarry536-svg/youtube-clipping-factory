"""Run python -m app.channel_maintenance [--offline] [--shorts verified.json].
--shorts accepts a JSON list of IDs verified in Studio. Without it all live
uploads remain unclassified. Save stdout privately. Apply only a reviewed
subset via --apply plan.json using the separate maintenance refresh token.
Plan format: {"private":[<exact proposed pair>], "edit":[{"id":"...",
"etag":"...", "set":{"title":"..."}}]}. No automatic or scheduled writes.
"""
import argparse
import itertools
import json
import os
import re
import time
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

CHANNEL = "UCfCOU-kxYelUEfgMalbON_Q"


def request(req):
    for attempt in range(3):
        try:
            with urlopen(req, timeout=30) as response:
                return json.loads(response.read() or b'{}')
        except HTTPError as exc:
            if req.get_method() != 'GET' or exc.code not in (429, 500, 502, 503, 504) or attempt == 2:
                raise RuntimeError(f"API request failed (HTTP {exc.code})") from None
            time.sleep(2 ** attempt)


def connect(write):
    env = os.environ
    key = 'YOUTUBE_MAINTENANCE_REFRESH_TOKEN'
    token = env[key] if write else env.get(key) or env['YOUTUBE_REFRESH_TOKEN']
    if write and token == env.get('YOUTUBE_REFRESH_TOKEN'):
        raise ValueError('Separate authorization required')
    data = urlencode(dict(client_id=env['YOUTUBE_OAUTH_CLIENT_ID'],
                          client_secret=env['YOUTUBE_OAUTH_CLIENT_SECRET'],
                          grant_type='refresh_token', refresh_token=token))
    auth = request(Request('https://oauth2.googleapis.com/token', data.encode()))
    if write and 'https://www.googleapis.com/auth/youtube.force-ssl' not in auth.get('scope', '').split():
        raise PermissionError('Missing maintenance scope')

    def api(resource, method='GET', body=None, etag=None, **params):
        headers = {'Authorization': 'Bearer ' + auth['access_token']}
        if etag:
            headers['If-Match'] = etag
        if body:
            headers['Content-Type'] = 'application/json'
        url = 'https://www.googleapis.com/youtube/v3/' + resource + '?' + urlencode(params)
        return request(Request(url, json.dumps(body).encode() if body else None, headers, method=method))

    return api


def videos(api, ids):
    result = {}
    for i in range(0, len(ids), 50):
        rows = api('videos', part='snippet,status,statistics,contentDetails',
                   id=','.join(ids[i:i+50]))['items']
        for row in rows:
            if row['snippet']['channelId'] != CHANNEL:
                raise ValueError('Foreign video')
            if row['status']['privacyStatus'] == 'public':
                result[row['id']] = row
    return result


def inventory(api):
    channels = api('channels', mine='true', part='snippet,contentDetails,brandingSettings')['items']
    if [c['id'] for c in channels] != [CHANNEL]:
        raise ValueError('Wrong channel')
    channel = channels[0]
    playlist = channel['contentDetails']['relatedPlaylists']['uploads']
    ids, params = [], {}
    while True:
        page = api('playlistItems', playlistId=playlist, part='contentDetails', maxResults=50, **params)
        ids.extend(item['contentDetails']['videoId'] for item in page['items'])
        if not page.get('nextPageToken'):
            break
        params['pageToken'] = page['nextPageToken']
    return channel, videos(api, ids)


def records(entries):
    result = {}
    for e in entries:
        vid = e.get('video_id')
        if vid and e.get('status') == 'succeeded' and e.get('visibility') == 'public' and e.get('channel_id') in (None, CHANNEL):
            result[vid] = e if vid not in result else {}
    return {k: v for k, v in result.items() if v}


def audit(rows, history):
    groups, review, proposals, seo = {}, [], [], {}
    for vid, row in rows.items():
        e = history.get(vid, {})
        digest = e.get('clip_sha256') or ''
        if re.fullmatch('[0-9a-f]{64}', digest):
            groups.setdefault(digest, []).append(vid)
        s = row['snippet']
        flags = []
        if not re.search(r'\bGTA\s*6\b', s['title'], re.I):
            flags.append('Check GTA 6 relevance before changing title')
        if not s.get('description', '').strip():
            flags.append('Missing description')
        if e.get('content_lane') == 'fiction' and 'fiction' not in (s['title'] + ' ' + s.get('description', '')).lower():
            flags.append('Label fan fiction')
        if len(s.get('tags', [])) > 20:
            flags.append('Review tag relevance')
        if flags:
            seo[vid] = flags
    for a, b in itertools.combinations(rows, 2):
        for field in ('script_key', 'timeline_key'):
            x, y = [history.get(v, {}).get('originality_evidence', {}).get(field) for v in (a, b)]
            if x and x == y:
                review.append([a, b, field])
    for digest, ids in groups.items():
        if len(ids) < 2:
            continue
        counts = {v: rows[v]['statistics'].get('viewCount') for v in ids}
        if None in counts.values():
            review.append([ids, 'missing views'])
            continue
        ranked = sorted(ids, key=lambda v: int(counts[v]), reverse=True)
        keep = ranked[0]
        if int(counts[keep]) == int(counts[ranked[1]]):
            review.append([ids, 'tie'])
            continue
        for drop in ranked[1:]:
            proposals.append(dict(keep=keep, drop=drop, sha256=digest,
                                  views={v: counts[v] for v in (keep, drop)},
                                  etags={v: rows[v]['etag'] for v in (keep, drop)}))
    return dict(proposals=proposals, review=review, seo=seo)


def apply(api, plan, rows, history, log):
    def record(event):
        log.write(json.dumps(event) + '\n')
        log.flush()
        os.fsync(log.fileno())

    if set(plan) - {'private', 'edit'}:
        raise ValueError('Only private and edit plans supported')
    allowed = audit(rows, history)['proposals']
    for pair in plan.get('private', []):
        if pair not in allowed:
            raise ValueError('Unapproved pair')
        ids = [pair['keep'], pair['drop']]
        fresh = videos(api, ids)
        if pair not in audit(fresh, history)['proposals']:
            raise ValueError('Stale pair')
        record({'before_private': fresh, 'pair': pair})
        target = fresh[ids[1]]
        status = {k: v for k, v in target['status'].items() if k in
                  ('license', 'embeddable', 'publicStatsViewable', 'selfDeclaredMadeForKids',
                   'containsSyntheticMedia')}
        status['privacyStatus'] = 'private'
        api('videos', method='PUT', part='status', etag=target['etag'],
            body={'id': ids[1], 'status': status})
        remaining = api('videos', part='status', id=','.join(ids))['items']
        if {r['id']: r['status']['privacyStatus'] for r in remaining} != {ids[0]: 'public', ids[1]: 'private'}:
            raise RuntimeError('Visibility unverified')
        record({'made_private': ids[1]})
    for edit in plan.get('edit', []):
        vid, change = edit['id'], edit['set']
        if vid not in rows or not change or set(change) - {'title', 'description', 'tags'}:
            raise ValueError('Invalid edit')
        row = videos(api, [vid])[vid]
        if row['etag'] != edit['etag']:
            raise ValueError('Stale edit')
        snippet = {k: v for k, v in row['snippet'].items() if k in
                   ('title', 'description', 'categoryId', 'tags', 'defaultLanguage', 'defaultAudioLanguage')}
        record({'before_edit': row, 'edit': edit})
        api('videos', method='PUT', part='snippet', etag=row['etag'],
            body={'id': vid, 'snippet': {**snippet, **change}})
        after = videos(api, [vid])[vid]['snippet']
        if any(after.get(k) != v for k, v in change.items()):
            raise RuntimeError('Edit unverified')
        record({'edited': vid})


def main():
    p = argparse.ArgumentParser()
    mode = p.add_mutually_exclusive_group()
    mode.add_argument('--offline', action='store_true')
    mode.add_argument('--apply', type=Path)
    p.add_argument('--shorts', type=Path)
    p.add_argument('--history', type=Path, default=Path('data/publication_history.json'))
    args = p.parse_args()
    history = records(json.loads(args.history.read_text())['entries'])
    if args.offline:
        rows = {v: {'snippet': {'title': e.get('title') or '', 'description': 'unknown'},
                    'statistics': {}} for v, e in history.items()}
        print(json.dumps(dict(source='history only', count=len(rows), **audit(rows, history))))
        return
    ids = json.loads(args.shorts.read_text()) if args.shorts else []
    if not isinstance(ids, list) or not all(isinstance(i, str) for i in ids):
        raise ValueError('Expected verified Shorts IDs')
    api = connect(bool(args.apply))
    channel, public = inventory(api)
    rows = {v: public[v] for v in ids if v in public}
    if args.apply:
        plan = json.loads(args.apply.read_text())
        with args.apply.with_suffix('.jsonl').open('x') as log:
            apply(api, plan, rows, history, log)
        return
    description = channel['snippet'].get('description', '').lower()
    print(json.dumps(dict(public=public, verified=list(rows), channel=channel['snippet'],
                          check_channel_terms=[t for t in ('gta', 'fiction', 'shorts') if t not in description],
                          **audit(rows, history)), indent=2))


if __name__ == '__main__':
    main()
