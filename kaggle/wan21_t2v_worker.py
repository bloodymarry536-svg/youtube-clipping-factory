"""Optional Kaggle-only Wan2.1 T2V-1.3B worker.

This file is intended for a Kaggle notebook with GPU enabled. It never starts from
GitHub Actions, never runs on CPU, and reserves a conservative 90 GPU minutes from
the persistent quota ledger before downloading weights or generating a clip.
"""
from __future__ import annotations

import json
import hashlib
import re
import time
import os
import signal
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
MODEL_ID = os.environ.get("WAN21_MODEL_ID", "Wan-AI/Wan2.1-T2V-1.3B-Diffusers")
RESERVED_MINUTES = 90
PORTRAIT_HEIGHT, PORTRAIT_WIDTH = 832, 480
SEED = 20261215
RAW_FPS = 16
NUM_FRAMES = 49  # 4*k+1; exceeds the existing Drive 2.5-second minimum.
MIN_REVIEW_SECONDS = 2.5


def validate_review_duration(raw, final):
    """Prevent benchmark exports too short for the existing Drive review path."""
    if any(not MIN_REVIEW_SECONDS <= info['duration'] <= 4.0 for info in (raw, final)):
        raise ValueError('Benchmark clip duration is outside the 2.5–4 second review window')
    if (raw['width'], raw['height']) != (PORTRAIT_WIDTH, PORTRAIT_HEIGHT):
        raise ValueError('Unexpected native portrait dimensions')
    if (final['width'], final['height']) != (1080, 1920) or final['fps'] != '60/1':
        raise ValueError('Unexpected final export dimensions or frame rate')



def benchmark_revision(value: str) -> str:
    if not re.fullmatch(r"[0-9a-f]{40}", value):
        raise ValueError("WAN21_MODEL_REVISION must be an exact 40-character Hugging Face commit SHA")
    return value


def probe_video(path: Path) -> dict:
    result = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_streams", "-show_format", "-of", "json", str(path)], check=True, capture_output=True, text=True, timeout=30)
    probe = json.loads(result.stdout)
    stream = probe["streams"][0]
    with path.open("rb") as handle:
        digest = hashlib.file_digest(handle, "sha256").hexdigest()
    return {"width": stream["width"], "height": stream["height"], "fps": stream["avg_frame_rate"], "duration": float(probe["format"]["duration"]), "sha256": digest}



def main() -> int:
    output = Path(os.environ.get("WAN21_OUTPUT_DIR", "/kaggle/working/wan21"))
    output.mkdir(parents=True, exist_ok=True)
    if os.environ.get("WAN21_ENABLE", "").strip() != "1":
        (output / "worker_status.json").write_text(json.dumps({
            "status": "disabled", "reason": "Set WAN21_ENABLE=1 in a manually started Kaggle GPU session."
        }, indent=2))
        return 0
    if not os.environ.get("KAGGLE_KERNEL_RUN_TYPE") or not Path("/kaggle/working").exists():
        raise SystemExit("Wan2.1 generation is restricted to an explicitly started Kaggle notebook.")
    import torch
    from app.niche.video_backend import select_video_backend
    backend = select_video_backend(
        kaggle_enabled=True,
        kaggle_session=bool(os.environ.get("KAGGLE_KERNEL_RUN_TYPE")),
        cuda_available=torch.cuda.is_available(),
    )
    if backend != "wan21":
        (output / "worker_status.json").write_text(json.dumps({
            "status": "cpu_fallback", "reason": "Kaggle CUDA GPU unavailable; use existing B-roll/procedural visuals."
        }, indent=2))
        return 0

    if MODEL_ID != "Wan-AI/Wan2.1-T2V-1.3B-Diffusers":
        raise SystemExit("This benchmark permits only the nominated Wan model.")
    revision = benchmark_revision(os.environ.get("WAN21_MODEL_REVISION", ""))
    if not os.environ.get("PROVIDER_QUOTA_LEDGER") or os.environ.get("WAN21_LEDGER_RESTORED") != "1":
        raise SystemExit("Set an explicit quota ledger path and WAN21_LEDGER_RESTORED=1 after restoring the durable ledger (or initializing it on the first run).")
    if any((output / name).exists() for name in ("wan21_raw_16fps.mp4", "wan21_scene_1080x1920_60fps.mp4")):
        raise SystemExit("Choose a fresh output directory; preserve prior benchmark artifacts.")
    from app.niche.provider_router import record_kaggle_minutes
    ledger = Path(os.environ["PROVIDER_QUOTA_LEDGER"])
    reservation = record_kaggle_minutes(RESERVED_MINUTES, ledger)
    if not reservation["allowed"]:
        (output / "worker_status.json").write_text(json.dumps({
            "status": "quota_exhausted", "used_minutes": reservation["used_minutes"],
            "weekly_limit_minutes": 1500, "reset_at": reservation["reset_at"]
        }, indent=2))
        return 0

    signal.signal(signal.SIGALRM, lambda _sig, _frame: (_ for _ in ()).throw(TimeoutError("Kaggle GPU reservation expired")))
    signal.alarm(RESERVED_MINUTES * 60)
    try:
        from diffusers import WanPipeline
        from diffusers.utils import export_to_video
    except ImportError as exc:
        raise SystemExit("Install diffusers, transformers, accelerate, and imageio-ffmpeg in Kaggle.") from exc

    prompt = os.environ.get(
        "WAN21_PROMPT",
        "Original fictional neon coastal city at dusk, art deco towers, palm silhouettes, "
        "wet reflective boulevard, magenta and cyan lighting, cinematic camera movement, no text or logos."
    )
    torch.backends.cuda.matmul.allow_tf32 = True
    started = time.monotonic()
    torch.cuda.reset_peak_memory_stats()
    pipe = WanPipeline.from_pretrained(MODEL_ID, revision=revision, torch_dtype=torch.float16)
    pipe.enable_model_cpu_offload()
    if hasattr(pipe, "enable_vae_slicing"):
        pipe.enable_vae_slicing()
    result = pipe(
        prompt=prompt, height=PORTRAIT_HEIGHT, width=PORTRAIT_WIDTH, num_frames=NUM_FRAMES,
        generator=torch.Generator(device="cpu").manual_seed(SEED),
        num_inference_steps=20, guidance_scale=5.0,
    )
    frames = result.frames[0]
    raw = output / "wan21_raw_16fps.mp4"
    export_to_video(frames, str(raw), fps=RAW_FPS)
    final = output / "wan21_scene_1080x1920_60fps.mp4"
    subprocess.run([
        "ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
        "-i", str(raw), "-vf",
        "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,fps=60,setsar=1",
        "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "24",
        "-pix_fmt", "yuv420p", "-r", "60", str(final)
    ], check=True, timeout=3600)
    raw_info, final_info = probe_video(raw), probe_video(final)
    validate_review_duration(raw_info, final_info)
    (output / "worker_status.json").write_text(json.dumps({
        "status": "complete_pending_review", "model": MODEL_ID, "model_revision": revision, "video": str(final),
        "prompt": prompt, "seed": SEED, "gpu": torch.cuda.get_device_name(0),
        "elapsed_seconds": round(time.monotonic() - started, 3),
        "peak_cuda_allocated_bytes": torch.cuda.max_memory_allocated(),
        "raw_probe": raw_info, "final_probe": final_info,
        "requested_frames": NUM_FRAMES, "native_fps": RAW_FPS,
        "native_dimensions_requested": [PORTRAIT_WIDTH, PORTRAIT_HEIGHT],
        "source_type": "synthetic_fiction_illustration", "rights_review": "pending", "visual_review": "pending",
        "production_eligible": False, "fps_conversion": "frame duplication, not native 60fps",
        "reserved_gpu_minutes": RESERVED_MINUTES, "weekly_gpu_cap_minutes": 1500,
        "resolution": "1080x1920", "fps": 60, "clip_duration_target_seconds": "2.5-4.0"
    }, indent=2))
    signal.alarm(0)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
