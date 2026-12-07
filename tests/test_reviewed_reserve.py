from pathlib import Path

import pytest

from app.niche.reviewed_reserve import verify_reserve
from app.youtube_publisher import _publication_clip_key


def test_reserve_stock_credit_must_appear_in_description():
    rights = {
        "evidence_reference": "Reviewed fixture",
        "voice_engine": "edge-tts:en-US-AndrewNeural",
        "permissions": dict.fromkeys((
            "original_commentary", "synthetic_voice", "source_cited",
            "no_game_footage_or_third_party_music", "stock_video_cleared",
        ), True),
        "stock_video": [{
            "license": "CC BY 3.0", "url": "https://example.com/stock",
            "license_url": "https://creativecommons.org/licenses/by/3.0/",
            "credit": "Example creator", "edits": "muted and cropped",
        }],
    }
    with pytest.raises(ValueError, match="complete description credit"):
        verify_reserve(rights, {"description": "No attribution"}, Path("unused.mp4"))


def test_reserve_and_daily_use_same_story_identity():
    clip = {"source_url": "https://example.com/story"}
    assert _publication_clip_key({"rights": {"mode": "reviewed_original"}}, clip) == (
        _publication_clip_key({"rights": {"mode": "original_news"}}, clip)
    )
