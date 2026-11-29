"""Optional Kaggle-only Wan2.1 T2V-1.3B worker.

This file is intended for a Kaggle notebook with GPU enabled. It never starts from
GitHub Actions, never runs on CPU, and reserves a conservative 90 GPU minutes from
the persistent quota ledger before downloading weights or generating a clip.
"""
from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
MODEL_ID = os.environ.get("WAN21_MODEL_ID", "Wan-AI/Wan2.1-T2V-1.3B-Diffusers")
RESERVED_MINUTES = 90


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

    from app.niche.provider_router import record_kaggle_minutes
    ledger = Path(os.environ.get("PROVIDER_QUOTA_LEDGER", "/kaggle/working/provider_quota.sqlite3"))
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
    pipe = WanPipeline.from_pretrained(MODEL_ID, torch_dtype=torch.float16)
    pipe.enable_model_cpu_offload()
    if hasattr(pipe, "enable_vae_slicing"):
        pipe.enable_vae_slicing()
    result = pipe(
        prompt=prompt, height=480, width=832, num_frames=33,
        num_inference_steps=20, guidance_scale=5.0,
    )
    frames = result.frames[0]
    raw = output / "wan21_raw_16fps.mp4"
    export_to_video(frames, str(raw), fps=16)
    final = output / "wan21_scene_1080x1920_60fps.mp4"
    subprocess.run([
        "ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
        "-i", str(raw), "-vf",
        "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,fps=60,setsar=1",
        "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "24",
        "-pix_fmt", "yuv420p", "-r", "60", str(final)
    ], check=True, timeout=3600)
    (output / "worker_status.json").write_text(json.dumps({
        "status": "complete", "model": MODEL_ID, "video": str(final),
        "reserved_gpu_minutes": RESERVED_MINUTES, "weekly_gpu_cap_minutes": 1500,
        "resolution": "1080x1920", "fps": 60, "clip_duration_target_seconds": "1.8-2.2"
    }, indent=2))
    signal.alarm(0)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
