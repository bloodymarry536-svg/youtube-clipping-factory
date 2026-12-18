"""Select only verified, attributed Drive tracks compatible with story context."""
import hashlib
import logging
from pathlib import Path
import httpx
from .spooky_drive_probe import authenticate_service_account, children, download

ROOT = "1sENDJO8x_4aPdVbib5o7pSPIWnMpYQt-"
# Verified Drive identity, checksum and attribution, not creative selection constants.
CATALOGUE = [
    ("comedy", "Investigations", "138BFmwWwqmOlWD2JuxTc0E7aZzYIrRHV", "699f7a3cd227dfe5c1e88099b45af57202bfe9d56f86b8b43e4252b65dd96768", "USUAN1100646"),
    ("comedy", "Sneaky Snitch", "1SoSiz8ELQ8KA92gUMBdBZrZM_kPxV8ED", "db1710333d68a215277f77e4e17e1a64bf4ed38f87c70f8d0f56b16b6aa4f884", "USUAN1100772"),
    ("ambient", "Long Note Three", "1rdbgMu-UQ8FFjM4-h3PfypHbVRVK-ugE", "e75aba4b754228c059e1f442e5d7c74d89fce876ce84cc0ea51dbfab4f2a9e27", "USUAN1100424"),
    ("emotional", "Man Down", "1hFQcCEAa7MfjXHLeQtfEL3dZCPQbqUDX", "a332f7cf24ee38d28d4fa770d78d39c93c5b203781d67ccbcc886e961beb121d", "USUAN1700086"),
    ("emotional", "Cryptic Sorrow", "1cmqozBxNKDO6AD0eAdoLMq4GC9vLAP_h", "e38a2cb44aa753a0bb55dad7e703cbe32e4a81fd20a5b7858b88cb063ddb612a", "USUAN1100276"),
    ("emotional", "Sad Trio", "1N2wbZNBdarExrKUaUs5vfkao5_t-fZhm", "b1a8322fb3aff1d27b320b21bdbec7ede1d6b00bb0007ddff58133e6fd237391", "USUAN1100089"),
    ("action", "Interloper", "1MvnfRhbyyMgQA7iIRQyV8UAaYZ6gL2DF", "f979f0a000e45e7007121ee9b4292f0aa17ec661512f6517ac84d2ad1cfabecd", "USUAN1100401"),
    ("action", "Gothamlicious", "1eKPChukiw1azOjuDlCrNK1sDQh4RLnfZ", "93a6849905d680e6c4dd5574b22cb5e28016a851426003f4fe8c497be2c45703", "USUAN1900049"),
    ("action", "Prelude and Action", "1YFM_cm1PjjGgBL4PSVJVHHkOCi4CJZJM", "104a25f501951939fe87292b6116fa82f4a4b7be22122805154b316451d4fefd", "USUAN1100887"),
    ("epic", "Five Armies", "196TIgESd0cGzuaDJxCtGecS_qaJWU-qh", "f56746c90756db04675a80ebd29e22253177a6fcc16f56602da62af9eae8d733", "USUAN1100875"),
    ("suspense", "Long Note Two", "1gp-usjxrqvqA6LofmUodUucA1m_h64lI", "53fd96b8fdcae5d2a9bb35a342cfb67344994952f76ff60ff94f56644262f93b", "USUAN1100420"),
    ("suspense", "The Escalation", "1pvr0Y8Om-P2z9_Lf_B-o9qXZi0KLJKy8", "7ac5c8397d395421db2f682ae8f39c8c04eff39d565f6d32745ac6c1d1f05a89", "USUAN1400041"),
    ("suspense", "Distant Tension", "1PFXQypLJ3jTXWrLfNJMqdfq2E0BE8_id", "03bcd22447645c3d26b2d3193e2638d380e5a7f5fa8ff2a4bab126feaf46c131", "USUAN1100257"),
    ("horror", "Darkest Child", "1yvHAltI_qHeGaPCDTE5-Bj4YkZxQRytr", "7591bd67ba227c2a3ffd97a6751c66e0b56d543ba91a6a2699a765191c880518", "USUAN1100783"),
    ("horror", "Trepidation", "1IemovFO8qG9Ebzd-dyePQRykQ20EGjLa", "630ab7b1c57fbc1f5c26fa3bb37ad04958a4a4d102a10f8b8073108bf7719f7f", "USUAN1100034"),
]
GENRES = {"comedy": ("comedy",), "horror": ("horror", "suspense"),
          "action": ("action", "epic"), "crime": ("suspense", "action"),
          "drama": ("emotional",), "emotional": ("emotional",),
          "mystery": ("suspense",), "twist": ("suspense",),
          "supernatural mystery": ("suspense",), "unexpected twist": ("suspense",)}
EMOTIONS = {"amusement": "comedy", "joy": "comedy", "fear": "horror",
            "excitement": "action", "empathy": "emotional", "sadness": "emotional",
            "suspense": "suspense", "curiosity": "suspense"}
log = logging.getLogger(__name__)


def prepare_drive_music(out, *, genre="", primary_emotion="", story_key="", recent_ids=(), beat_emotions=()):
    """Match genre first; use emotion if genre missing. Never force incompatible music."""
    genre = str(genre or "").strip().lower()
    emotion = str(primary_emotion or "").strip().lower()
    categories = GENRES.get(genre) or ((EMOTIONS[emotion],) if emotion in EMOTIONS else ())
    if beat_emotions:
        mapping = {**EMOTIONS, "triumph": "epic", "relief": "emotional"}
        weights = {cat: sum(1 for mood in beat_emotions if mapping.get(mood) == cat)
                   + 2 * (mapping.get(emotion) == cat) for cat in categories}
        categories = tuple(sorted(categories, key=lambda cat: -weights[cat]))
    report = {"beat_emotions": list(beat_emotions), "genre": genre, "primary_emotion": emotion, "requested_categories": list(categories)}
    if not categories:
        return None, dict(report, status="unavailable", reason="unknown_music_context")
    target = None
    try:
        with httpx.Client(timeout=httpx.Timeout(30, connect=10)) as client:
            authenticate_service_account(client)
            folders = {e.get("name", "").lower(): e["id"] for e in children(client, ROOT)
                       if e.get("mimeType") == "application/vnd.google-apps.folder"}
            candidates = []
            for category in categories:
                if category not in folders:
                    continue
                for entry in children(client, folders[category]):
                    for mood, title, track_id, sha, isrc in CATALOGUE:
                        if (mood != category or entry.get("id") != track_id
                                or entry.get("name") != title + ".mp3"
                                or entry.get("mimeType") not in {"audio/mpeg", "audio/mp3"}
                                or not 0 < int(entry.get("size") or 0) <= 40 * 1024 * 1024):
                            continue
                        candidates.append((category, title, track_id, sha, isrc, entry))
            if not candidates:
                return None, dict(report, status="unavailable", reason="no_compatible_verified_track")
            recent = list(recent_ids)
            candidates.sort(key=lambda x: (categories.index(x[0]), recent.count(x[2]),
                hashlib.sha256(f"{story_key}:{x[2]}".encode()).hexdigest()))
            category, title, track_id, sha, isrc, entry = candidates[0]
            target = Path(out) / (title + ".mp3")
            target.parent.mkdir(parents=True, exist_ok=True)
            if download(client, entry, target) != sha:
                raise ValueError("Music hash mismatch")
        credit = (f'Music: "{title}" by Kevin MacLeod (incompetech.com), '
                  'CC BY 4.0 https://creativecommons.org/licenses/by/4.0/ — excerpt, trimmed and mixed. '
                  f'Source: https://incompetech.com/music/royalty-free/index.html?isrc={isrc}')
        return target, dict(report, status="verified", category=category, drive_id=track_id,
                            sha256=sha, attribution=credit)
    except Exception as exc:
        if target is not None:
            target.unlink(missing_ok=True)
        log.warning("Optional Drive music unavailable: %s", type(exc).__name__)
        return None, dict(report, status="unavailable", reason=type(exc).__name__)
