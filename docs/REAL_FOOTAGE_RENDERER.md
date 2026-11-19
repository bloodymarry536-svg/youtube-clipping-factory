# GTA NEXT real-footage renderer

This renderer cuts **actual locally supplied moving video** into a vertical 9:16 Short. It does not generate fake gameplay, fetch footage, or establish rights by itself.

## Required inputs

- A local folder containing video clips that the operator is authorised to edit.
- A JSON manifest with clip in/out points and optional restrained lower-third hook text.
- Explicit rights attestations and HTTPS evidence URLs for (1) the creator's recording/editing permission, (2) commercial rights to the underlying game footage from the publisher, and (3) all third-party music/assets.
- Optional locally supplied music with `music_authorized: true`.

A public YouTube video, a Creative Commons label on a creator upload, or creator permission alone does **not** prove commercial rights to Rockstar game footage. The renderer blocks unless all three rights attestations and evidence URLs are present. These are operator attestations; the code does not independently verify the legal sufficiency of the evidence.

## Manifest example

```json
{
  "width": 1080,
  "height": 1920,
  "fps": 30,
  "rights": {
    "creator_permission": true,
    "game_publisher_commercial_rights": true,
    "third_party_clearance": true,
    "evidence_urls": {
      "creator_permission": "https://example.com/creator-permission",
      "game_publisher_commercial_rights": "https://example.com/publisher-license",
      "third_party_clearance": "https://example.com/music-and-assets"
    }
  },
  "clips": [
    {"path": "gameplay_01.mp4", "start": 12.0, "end": 18.5, "text": "VICE CITY DOESN'T SLEEP"},
    {"path": "gameplay_02.mp4", "start": 42.0, "end": 49.0, "text": "EVERY CHOICE HAS A PRICE"}
  ],
  "music_path": "original_score.wav",
  "music_authorized": true
}
```

Paths are relative to the manifest directory and cannot escape it. Each segment is 1-12 seconds; total runtime is at most 60 seconds. Output is scaled/cropped to vertical, cut in sequence, given restrained fades and optional lower-third text, encoded H.264/AAC, and checked with ffprobe before the final MP4 is accepted.

## Run

```bash
python -c "from app.footage_renderer import render_footage_script; render_footage_script('media/manifest.json', 'output/gta-next-short.mp4')"
```

## Limitations

- No downloading, scraping, or automatic source discovery.
- No automatic legal review; an evidence URL is not a legal determination.
- No cloud worker, scheduling, upload or publish integration is added by this module.
- No output should be published until the rights and quality review gates pass.
