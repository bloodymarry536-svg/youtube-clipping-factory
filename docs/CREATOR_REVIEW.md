# Reviewed creator Shorts

Run the reviewed intake with the same CLI that launches the GTA feed pipeline. The example registry contains three archive-based explainers, along with exact footage hashes, source citations, narration and editorial cue points. It is intentionally a separate input mode. GTA feed selection and reviewed media intake have different source and publishing contracts.

## Reproduce a private batch

Install the existing renderer dependencies from `requirements.txt` and `requirements-rendering.txt`, plus FFmpeg and the DejaVu fonts. Provision a local faster-whisper model and set `WHISPER_MODEL_PATH` to its directory. V1 uses Edge Andrew Neural when reachable and its original Kokoro lane as a fallback. For a network that requires an HTTPS proxy for WebSockets, configure the trusted CA and the standard `WSS_PROXY` setting.

Place each registry entry's `download_url` next to a copy of the registry under its `file` name. The original URLs and quotes are part of that registry. The runner rejects footage whose SHA-256 differs, even if the URL is unchanged.

```sh
export YOUTUBE_UPLOAD_ENABLED=false
export YOUTUBE_PUBLIC_AUTOPUBLISH_ENABLED=false
export YOUTUBE_DEFAULT_VISIBILITY=private
python -m app.niche.run --reviewed-stories work/creator/creator_review_examples.json \
  --out work/creator/batch --ledger work/creator/state/history.json
python -m app.niche.publisher_adapter --manifest work/creator/batch/manifest_reviewed.json \
  --out work/creator/batch/publisher --quality-approved --dry-run-only
for clip in 1 2 3; do
  python -m app.youtube_publisher --manifest work/creator/batch/publisher/render_manifest.json \
    --clip "$clip" --dry-run
done
```

Use a persistent state directory across batches. Each successful Short writes its reviewed family, canonical source and exact footage hash before the next entry. Re-running the same registry and output directory validates the existing checkpoints and resumes incomplete stages. A different batch cannot consume the same family, canonical source or exact bytes. Reviewed families are supplied by the editor. Perceptual matching of re-encoded clips and automatic story-family assignment are outside this intake.

## Execution and release boundary

- The reviewed path uses the existing neural voice, measured word timing, reaction selector and compositor, music rotation and slicer, CTA asset, FFmpeg final renderer and quality gates. Cuts use a spoken cue and operator-reviewed archival in/out range. Archival frames keep their aspect ratio, original colors and native timing. Source audio is retained as an ambient stem. No reaction, zoom or transition touches the archival picture. Captions sit below the source picture.
- The GIF selector prefers a suitable animation over a still reaction and requires moving video as its base. With no eligible moving footage it asks the caller to reacquire or skip. The example uses two reactions per Short, one per illustration, so the evidence segment stays clear.
- The existing automated production workflow remains the publishing route for eligible GTA manifests. The existing publisher verifies the payload, media digest and audible audio for these three experimental clips in dry-run mode. Both the adapter and publisher enforce the preview restriction. The registered sources and their derivatives still require owner approval for release, including any underlying archival soundtrack.
- The experimental creator discovery wrapper now supplies inputs through the runner interface. Adaptive visual checkpoints bind both the MP4 and shot report, plus reviewed source evidence and visual flags. The branch retains earlier provider probes, stand-alone B-roll reviews, baseline workflows and checkpoint tags as historical or diagnostic paths.
- The production writer already loads versioned owner feedback from `config/creator_feedback.json`. The reviewed registry is editorial input. The analytics learner consumes actual YouTube metrics when valid OAuth and uploaded IDs are available and skips unchanged observations. Both publisher workflows carry learning features from the matching clip. No live audience measurements are implied by a local dry run.

## Autonomous GTA Online previews

The same entry point can discover recent Rockstar-authored GTA Online announcements from the official Steam app feed. It selects grounded narration through the existing writer contract. It checks Wikimedia Commons licences and source checksums, measures motion in the downloaded videos, chooses continuous source windows without operator timestamps, and plans a no-loop edit using the existing adaptive shot planner. The real-world videos remain labelled as illustrations. The pipeline does not acquire unapproved GTA gameplay.

For a no-key run, start a local llama.cpp server on loopback with a free model such as Qwen2.5 1.5B Instruct GGUF. Set its alias as `NICHE_LOCAL_CREATOR_MODEL`. The default port is 3099. The server and model are optional external runtime components and are outside the CI installation. The runner sends prompts directly to loopback when configured.

```sh
llama-server -m /path/to/qwen2.5-1.5b-instruct-q4_k_m.gguf \
  --alias qwen2.5-1.5b-instruct-q4_k_m --host 127.0.0.1 --port 3099
export NICHE_LOCAL_CREATOR_MODEL=qwen2.5-1.5b-instruct-q4_k_m
export WHISPER_MODEL_PATH=/path/to/faster-whisper-model
export YOUTUBE_UPLOAD_ENABLED=false YOUTUBE_PUBLIC_AUTOPUBLISH_ENABLED=false
python -m app.niche.run --autonomous-gta --count 3 \
  --out work/gta/batch --ledger work/gta/state/history.json
```

Use a new output directory and the same GTA ledger for each independent batch. Keep the versioned owner feedback in the repository or point `NICHE_CREATOR_FEEDBACK` to a durable copy. The ledger records the story and the original footage checksums actually used. It rejects previously used source bytes and stories that match prior topics. The state directory also holds music rotation and YouTube learning observations. Use the same batch directory to resume verified intermediates. A different ledger from the reviewed-science examples keeps their schemas independent.

The manifest records the writer, dated publisher evidence, per-shot licences and source windows, and the caption and render checkpoints. Eligibility checks cover licence metadata, matching concepts, moving frames and sampled near-duplicates. They do not independently prove a clip's rights chain or semantic fit. Use the same publisher dry-run commands above. Autonomous previews remain upload-disabled, including when all render and publisher payload checks pass.
