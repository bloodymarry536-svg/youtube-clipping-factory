# Experimental Intelligent Portrait Director

The portrait director is opt-in and is not wired into the locked Short V1 or production pipeline. It uses FFprobe for metadata; OpenCV is optional and lazily imported for sparse motion/cut screening only. No paid inference or model downloads occur. Motion saliency is not semantic subject detection and receives zero semantic confidence.

The director supports metadata/provenance-aware ranking, static reviewed-box crops, adaptive crops from externally verified per-frame subject boxes, cut resets, SAR/rotation-aware FFmpeg filters, and an atomic exact-SHA256 analysis cache keyed by shot interval, output aspect, algorithm version, and configuration. It rejects missing/low-confidence evidence instead of blind center cropping. Adaptive crop motion does not stabilize or otherwise alter the source camera motion. Effective crop resolution is reported separately from output size; upscaled pixels are not labeled native HD.

`render_portrait` is a one-source experimental FFmpeg adapter producing 1080x1920 at 60 fps in one video encode. Its frame geometry is aspect preserving and has no padding/filler. It leaves downstream composition/captions to the caller. The API does not claim that automated checks establish subjective cinematic quality.

Run `pytest -q tests/test_portrait_director.py` for geometry, confidence, cache, optional sparse OpenCV scan, and actual synthetic moving-subject FFmpeg render tests. Rendering requires local `ffmpeg`/`ffprobe`; OpenCV checks skip when unavailable. Review output paths and source rights are operator responsibilities. The tests do not establish Coverr license eligibility or approve any production footage.
