import tempfile
import unittest
from unittest.mock import Mock, patch
from urllib.error import HTTPError

from app import channel_maintenance as m


def video(vid, views, privacy='public'):
    return dict(id=vid, etag=vid, status=dict(privacyStatus=privacy),
                snippet=dict(channelId=m.CHANNEL, title='GTA 6', categoryId='20'),
                statistics=dict(viewCount=str(views)))


class Maintenance(unittest.TestCase):
    def setUp(self):
        self.rows = {'a': video('a', 4), 'b': video('b', 2)}
        self.history = dict.fromkeys(self.rows, dict(clip_sha256='f' * 64))
        self.plan = dict(private=m.audit(self.rows, self.history)['proposals'])

    def test_evidence(self):
        self.assertEqual(self.plan['private'][0]['drop'], 'b')
        self.assertFalse(m.audit(self.rows, {})['proposals'])
        self.rows['b'] = video('b', 4)
        self.assertFalse(m.audit(self.rows, self.history)['proposals'])
        self.rows['b']['statistics'].clear()
        self.assertFalse(m.audit(self.rows, self.history)['proposals'])

    def test_pagination(self):
        channel = dict(id=m.CHANNEL, contentDetails=dict(relatedPlaylists=dict(uploads='u')))
        api = Mock(side_effect=[dict(items=[channel]),
                                dict(items=[dict(contentDetails=dict(videoId='a'))], nextPageToken='next'),
                                dict(items=[dict(contentDetails=dict(videoId='b'))]),
                                dict(items=[video('a', 4), video('b', 2, 'private')])])
        self.assertEqual(list(m.inventory(api)[1]), ['a'])
        self.assertEqual(api.call_args_list[2].kwargs['pageToken'], 'next')

    def test_wrong_channel(self):
        with self.assertRaises(ValueError):
            m.inventory(Mock(return_value=dict(items=[dict(id='other')])))

    def test_stale(self):
        for b in [video('b', 9), video('b', 2, 'unlisted')]:
            api = Mock(return_value=dict(items=[self.rows['a'], b]))
            with tempfile.TemporaryFile('w+') as log, self.assertRaises(ValueError):
                m.apply(api, self.plan, self.rows, self.history, log)
            self.assertEqual(api.call_count, 1)

    def test_private(self):
        api = Mock(side_effect=[dict(items=list(self.rows.values())), {}, dict(items=[video("b", 2, "private"), self.rows["a"]])])
        with tempfile.TemporaryFile('w+') as log:
            m.apply(api, self.plan, self.rows, self.history, log)
        self.assertEqual(api.call_args_list[1].kwargs, dict(method='PUT', part='status', etag='b',
                         body={'id': 'b', 'status': {'privacyStatus': 'private'}}))

    def test_reject_old_plan(self):
        api = Mock()
        with tempfile.TemporaryFile('w+') as log, self.assertRaises(ValueError):
            m.apply(api, {'delete': self.plan['private']}, self.rows, self.history, log)
        api.assert_not_called()

    def test_edit(self):
        updated = video('a', 4)
        updated['snippet']['description'] = 'Fan fiction'
        api = Mock(side_effect=[dict(items=[self.rows['a']]), {}, dict(items=[updated])])
        with tempfile.TemporaryFile('w+') as log:
            m.apply(api, dict(edit=[dict(id='a', etag='a', set=dict(description='Fan fiction'))]),
                    self.rows, self.history, log)
        self.assertEqual(api.call_args_list[1].kwargs['body']['snippet'], dict(title='GTA 6', categoryId='20', description='Fan fiction'))

    @patch.object(m, 'time')
    @patch.object(m, 'urlopen')
    def test_quota(self, fetch, clock):
        for code, count in [(403, 1), (429, 3)]:
            fetch.reset_mock()
            fetch.side_effect = HTTPError('', code, '', {}, None)
            with self.assertRaises(RuntimeError):
                m.request(m.Request('https://example.com'))
            self.assertEqual(fetch.call_count, count)

    def test_scope(self):
        with patch.dict(m.os.environ, YOUTUBE_MAINTENANCE_REFRESH_TOKEN='other',
                        YOUTUBE_OAUTH_CLIENT_ID='test', YOUTUBE_OAUTH_CLIENT_SECRET='test'), \
                patch.object(m, 'request', return_value={}), self.assertRaises(PermissionError):
            m.connect(True)
