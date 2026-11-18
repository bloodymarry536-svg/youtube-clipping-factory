# Original motion-graphics job path

This branch connects the standalone FFmpeg cinematic renderer to the existing authenticated job queue.

## Submit a scene job

POST a form field named `scene_script` to `/motion-graphics`, using an existing JSON filename from the configured `creative_scenes_dir` (default `scenes`). The endpoint requires the same dashboard authentication as other job actions.

Example form value: `sample_gta_next.json`.

The endpoint validates that the filename is a regular JSON file directly inside the configured scene directory, computes its SHA-256, and queues a deduplicated job. The digest is persisted with the job. The worker rechecks the digest before rendering so edits made after submission are rejected rather than silently changing the queued job.

## Processing and safety

- The normal worker claims the queued job and routes it to the cinematic renderer.
- The output is written to `output/job-<id>/original-motion.mp4` with a SHA-256 manifest.
- The worker records the job as `review`; `quality_approved` is always false.
- Scene scripts must be silent. Audio is rejected in this queued path until there is a separate rights-bound audio intake. The standalone renderer's optional audio capability does not bypass this restriction.
- Script paths, symbolic links, traversal attempts and script mutation after queueing are rejected.
- This path uses original typography and generated backgrounds. It does not include GTA gameplay or establish any licence for Rockstar material.
- It does not call the YouTube publisher, does not schedule posts, and cannot upload automatically.

## Configuration

Set `CREATIVE_SCENES_DIR` to the directory containing operator-authored JSON scene scripts. Default: `scenes`.
