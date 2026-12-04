# Portrait Director Experimental Verification

## Environment

- Branch: experiment/unified-system-v2
- Baseline HEAD at start: 7eccdbc
- Python: 3.11.18 (`/home/codespace/.cache/ycf-python311/bin/python`)
- pytest: 8.4.2
- OpenCV: 4.14.0.94
- FFmpeg: 6.1.1
- FFprobe: 6.1.1

## Test Results

- Portrait suite: 22 passed
- Full pytest suite: 463 passed, 16 warnings
- Relevant renderer/adaptive smoke subset: 27 passed
- V1 locked file hashes: all 8 entries unchanged

## Generated Artifacts

- `synthetic-moving-source.mp4`: 2-second synthetic 1920x1080 moving subject fixture
- `synthetic-moving-adaptive.mp4`: 1080x1920, 60 fps, 2.0 seconds
- `synthetic-moving-contact-sheet.jpg`: 4-sample contact sheet
- `approved-local-native.mp4`: 1080x1920, 60 fps, 2.0 seconds
- `approved-local-contact-sheet.jpg`: 4-sample contact sheet
- `cache-benchmark.json`: cold/warm cache timing payload

## Automated Verification

- Both MP4s were decoded by OpenCV at five representative frame positions.
- Both reported 1080x1920 dimensions and `60/1` FPS through FFprobe.
- Both reported a 2.0-second duration.
- The synthetic subject threshold detected subject pixels in all five sampled frames.
- The local asset was selected from existing B-roll and is native 9:16; human visual subject/action review is still required.
- Cold cache: 0.006106 seconds
- Warm cache: 0.000353610 seconds

## Limitations

- Automated checks verify dimensions, duration, decodeability and synthetic subject retention; they do not prove semantic action quality.
- The local contact sheet requires human visual review for framing, attention continuity and caption/platform UI safety.
- No paid API, model download, YouTube publish or main merge was performed.
- No CI run or CI link was available in this local session.
