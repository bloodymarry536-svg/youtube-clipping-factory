import io
import numpy as np
from PIL import Image
import pytest
from app.niche.quality_gate import inspect_image_bytes,reject_google_news_image_url,validate_story_script,assert_distinct_static_images
from app.niche.collect import parse_feed
from app.niche.cards import Card
from app.niche.seo import build_metadata
def png(im):
 b=io.BytesIO();im.save(b,format="PNG");return b.getvalue()
def test_google_news_rss_item_blocks_google_image_hosts():
 rss='<rss><channel><item><title>GTA 6 Vice City gameplay report</title><link>https://news.google.com/rss/articles/CBMiQ0FVX3lxTE9uZ2xvYk5wQkVYQmV3</link><description>Latest Grand Theft Auto VI gameplay details.</description><pubDate>Mon, 30 Nov 2026 10:00:00 GMT</pubDate></item></channel></rss>'
 assert parse_feed(rss,"Google News")
 assert reject_google_news_image_url("https://news.google.com/rss/articles/CBMi")
 assert reject_google_news_image_url("https://lh3.googleusercontent.com/news-logo")
 assert not reject_google_news_image_url("https://images.example.com/scene.jpg")
def test_synthetic_google_g_blue_icon_is_rejected():
 p=np.full((256,256,3),255,dtype=np.uint8);p[36:220,36:220]=[66,133,244]
 assert not inspect_image_bytes(png(Image.fromarray(p)))["ok"]
def test_distinct_images_pass_and_duplicate_static_frame_fails(tmp_path):
 data=png(Image.fromarray(np.random.default_rng(42).integers(0,256,(256,256,3),dtype=np.uint8)))
 assert inspect_image_bytes(data)["ok"]
 a=tmp_path/"a.png";b=tmp_path/"b.png";a.write_bytes(data);b.write_bytes(data)
 with pytest.raises(ValueError,match="reused"):assert_distinct_static_images([a,b])
def test_broken_script_rejected_and_complete_story_accepted():
 with pytest.raises(ValueError,match="headline-fragment"):
  validate_story_script("Your next escape may depend on police alone could vehicle matter more than expected. The reveal loops to the route.")
 valid=("GTA six makes coastal routes matter when every second counts. "
 "Which part of police response changes the plan, and what does the report confirm about the choices players face during a difficult escape? "
 "But mission choices add a different pressure, because the report describes a practical trade-off rather than a simple upgrade once the action moves beyond the opening moment. "
 "The reveal circles back to coastal routes; what should players watch before deciding how this detail could change the next mission when more official footage becomes available?")
 assert len(validate_story_script(valid))==4
 three="GTA six changes the coastal route. Rockstar confirmed three regions with wetlands and roads. That gives players more ways to explore the map."
 five="GTA six changes the coastal route. Rockstar confirmed three regions. The report describes wetlands and roads. Players can explore different terrain. More official details may clarify the map."
 assert len(validate_story_script(three))==3
 assert len(validate_story_script(five))==5
 with pytest.raises(ValueError,match="3-5 complete sentences"):
  validate_story_script("Only one sentence is not enough.")
def test_metadata_has_no_episode_boilerplate():
 card=Card("GTA 6 Vice City map details","https://news.example/story","News Desk","2026-11-30","news",summary="A report describes map details.")
 meta=build_metadata(card,{"season_number":1,"episode_number":1,"episode_label":"S1E1","episode_beat":"VICE CITY FILES"})
 assert "S1E1" not in meta["title"] and "Season" not in meta["description"]
 assert "VICE CITY FILES" not in meta["description"]
 assert "#GTA6 #GrandTheftAuto6 #ViceCity #Shorts" in meta["description"]

def test_procedural_fallback_has_six_distinct_compositions():
 from app.niche.cinematic import _fallback_layers
 filters=[_fallback_layers(1080,1920,i) for i in range(19)]
 assert len(set(filters))==19

# Regression coverage for the procedural fallback control-flow fix.

def test_video_pixel_gate_decodes_real_distinct_frames(tmp_path):
 import shutil,subprocess
 from app.niche.quality_gate import validate_video_pixels
 if not shutil.which("ffmpeg"): pytest.skip("ffmpeg unavailable")
 video=tmp_path/"pixel-test.mp4"
 subprocess.run(["ffmpeg","-nostdin","-hide_banner","-loglevel","error","-y","-f","lavfi","-i","testsrc2=size=320x568:rate=12:duration=4","-pix_fmt","yuv420p","-c:v","libx264",str(video)],check=True)
 result=validate_video_pixels(video)
 assert result["sampled_frames"]>=3 and result["unique_frames"]>=3

# CI refresh after metadata and fixture regression updates.

# Re-run CI after relaxing duplicate per-beat length checks; story structure validates hooks.

# Trigger CI after hard-gate fixture alignment.

# Assert every generated procedural shot remains visually distinct across a full Short.


@pytest.mark.parametrize("filler", [
    "Which clue matters most before players trust the headline?",
    "But the bigger question remains unresolved for players.",
    "The BIGGER question remains unresolved.",
])
def test_observed_empty_suspense_is_rejected_before_synthesis(filler):
    script = "A watch appears on the counter. " + filler + " The shopkeeper locks the door. The customer leaves."
    with pytest.raises(ValueError, match="fallback phrase"):
        validate_story_script(script)


def test_specific_uncertainty_is_not_blanket_rejected():
    script = ("The footage shows a watch on a counter. "
              "The source does not establish whether the shop accepts watches for resale. "
              "The price and interaction menu are not visible.")
    assert len(validate_story_script(script)) == 3
