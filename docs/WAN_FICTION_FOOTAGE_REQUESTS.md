# Wan2.1 footage-gap workflow (review only)

The daily fiction workflow exports `wan21-requests.json` in its artifact when a Drive beat has no eligible clip. A request identifies the story, missing beat, prompt and a descriptive filename. No paid inference service is called.

1. Download the JSON from the workflow artifact. Make it accessible in a manually started Kaggle GPU notebook with internet access and the repository checked out.
2. Install Diffusers, Transformers, Accelerate, imageio-ffmpeg and other existing worker dependencies in that notebook; use the notebook's CUDA-enabled PyTorch rather than the GitHub CPU installer.
3. Set `WAN21_ENABLE=1`, `WAN21_REQUESTS_PATH=/path/to/wan21-requests.json`, and optionally `WAN21_MAX_CLIPS=1` (up to 4). Run `python kaggle/wan21_t2v_worker.py`. Use an actually available free GPU session; the worker refuses non-Kaggle/CPU execution and reserves its existing GPU time budget.
4. Inspect the resulting MP4s and `wan21-generated.json`. The generated scenes are original illustrative video, not official game footage. The worker records hashes and provenance; neither rights nor visual fit are automatically approved.
5. Only after reviewing the footage and confirming rights, place approved clips in the existing authorized Drive footage pool under appropriate categories with their descriptive filenames. The existing renderer validates distinctness, duration, source, and publication rights. No direct generated-clip upload to YouTube is added.

Generated request clips are about three seconds long to meet the existing Drive review minimum of 2.5 seconds. They are upscaled to vertical 1080×1920 at 60 fps, not native 1080p generation. Kaggle free GPU availability and quota are not guaranteed. No live GPU generation is claimed by CI.
