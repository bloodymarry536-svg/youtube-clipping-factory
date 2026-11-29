"""Daily generation and bounded rolling storage for silent vertical B-roll clips."""
from __future__ import annotations
import json, os, re, shutil, subprocess, tempfile, urllib.error, urllib.request
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

WIDTH, HEIGHT, FPS, CLIP_SECONDS = 1080, 1920, 60, 12
POOL_LIMIT, ROTATE_BATCH, IMAGE_TIMEOUT_SECONDS = 50, 4, 12
SHOT_SEEDS = (
 "Wide aerial establishing shot of an original fictional neon Florida coastal metropolis at dusk, art deco skyline, palms, magenta and cyan lights, wet reflections",
 "Street-level view through an original fictional neon waterfront district, art deco hotels, palm trees, humid haze, cinematic reflections",
 "Elevated view across a fictional coastal city marina at sunset, pink-orange sky, cyan neon, dramatic atmospheric depth",
 "Low-angle cinematic view of a fictional neon boulevard, palm silhouettes, glowing storefronts, rain-slick pavement, deep perspective",
)
VIDEO_EXTENSIONS = {".mp4", ".mov", ".mkv", ".webm"}

def gemini_scene_prompts(api_key: str | None = None, *, timeout: int = 12) -> list[str]:
 key = api_key or os.environ.get("GEMINI_API_KEY")
 if not key: return list(SHOT_SEEDS)
 payload = {"contents":[{"parts":[{"text":"Return exactly four distinct image prompts, one per line. Original fictional neon Florida coastal-city environments; no game screenshots, game assets, logos, named characters, text, captions, watermarks or copyrighted designs. Different camera angles and locations, advertiser-friendly. No numbering; under 65 words each."}]}],"generationConfig":{"temperature":0.85,"maxOutputTokens":500}}
 from .gemini_models import endpoint, gemini_model_candidates, mark_unavailable
 for model in gemini_model_candidates():
  request=urllib.request.Request(endpoint(model),data=json.dumps(payload).encode(),headers={"Content-Type":"application/json","x-goog-api-key":key},method="POST")
  try:
   with urllib.request.urlopen(request,timeout=timeout) as response: data=json.loads(response.read(100000).decode())
   raw=data["candidates"][0]["content"]["parts"][0]["text"]
   prompts=[re.sub(r"^\s*(?:\d+[.)-]|[-*])\s*","",line).strip() for line in raw.splitlines()]
   prompts=[p for p in prompts if len(p)>=35][:4]
   if len(prompts)==4: return prompts
  except urllib.error.HTTPError as exc:
   if exc.code==404: mark_unavailable(model); continue
   break
  except Exception: break
 return list(SHOT_SEEDS)

def fetch_flux_image(prompt: str, output: Path, *, timeout: int=12, opener=None) -> Path:
 timeout=min(12,max(1,int(timeout)))
 url="https://image.pollinations.ai/prompt/"+quote(prompt,safe="")+f"?width={WIDTH}&height={HEIGHT}&model=flux&nologo=true"
 request=urllib.request.Request(url,headers={"User-Agent":"Daily-Broll-Studio/1.0","Accept":"image/*"})
 with (opener or urllib.request.urlopen)(request,timeout=timeout) as response: data=response.read(20000001)
 valid=data.startswith(b"\x89PNG\r\n\x1a\n") or data.startswith(b"\xff\xd8\xff") or (data[:4]==b"RIFF" and data[8:12]==b"WEBP")
 if not valid or len(data)<8192 or len(data)>20000000: raise ValueError("FLUX returned an invalid or oversized image")
 output=Path(output); output.parent.mkdir(parents=True,exist_ok=True); output.write_bytes(data); return output

def render_silent_clip(image: Path, output: Path, *, ffmpeg="ffmpeg", runner=subprocess.run) -> Path:
 if shutil.which(ffmpeg) is None: raise RuntimeError("FFmpeg is required to render daily B-roll")
 frames=FPS*CLIP_SECONDS
 graph=(f"scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=increase,crop={WIDTH}:{HEIGHT},"
  f"zoompan=z='min(zoom+0.00045,1.08)':x='iw/2-(iw/zoom/2)+sin(on/95)*18':"
  f"y='ih/2-(ih/zoom/2)+cos(on/120)*14':d={frames}:s={WIDTH}x{HEIGHT}:fps={FPS},setsar=1")
 output=Path(output); output.parent.mkdir(parents=True,exist_ok=True)
 cmd=[ffmpeg,"-nostdin","-hide_banner","-loglevel","error","-y","-loop","1","-framerate","1","-i",str(image),"-vf",graph,"-frames:v",str(frames),"-t",str(CLIP_SECONDS),"-an","-c:v","libx264","-preset","veryfast","-crf","20","-b:v","2M","-maxrate","2M","-bufsize","4M","-pix_fmt","yuv420p","-r",str(FPS),"-movflags","+faststart",str(output)]
 runner(cmd,check=True,capture_output=True,text=True,timeout=180)
 if not output.is_file() or output.stat().st_size<1024: raise RuntimeError("FFmpeg did not produce a valid B-roll clip")
 return output

def prune_pool(pool_dir: Path, *, limit=POOL_LIMIT, batch_size=ROTATE_BATCH) -> list[Path]:
 pool_dir=Path(pool_dir)
 clips=sorted((p for p in pool_dir.iterdir() if p.is_file() and not p.is_symlink() and p.suffix.lower() in VIDEO_EXTENSIONS),key=lambda p:(p.stat().st_mtime_ns,p.name)) if pool_dir.is_dir() else []
 removed=[]
 while len(clips)>limit:
  victims=clips[:min(len(clips),max(batch_size,len(clips)-limit))]
  for path in victims: path.unlink(missing_ok=True); removed.append(path)
  clips=clips[len(victims):]
 return removed

def generate_daily_clips(pool_dir=Path("data/generated_broll"), *, count=4, prompts=None, ffmpeg="ffmpeg") -> list[Path]:
 if count!=4: raise ValueError("Daily B-roll Studio is configured for exactly four clips per run")
 pool_dir=Path(pool_dir); pool_dir.mkdir(parents=True,exist_ok=True)
 (pool_dir/"RIGHTS_CONFIRMED.txt").write_text("Original AI-generated imagery; no third-party footage or audio. Silent clips.\n",encoding="utf-8")
 scenes=prompts or gemini_scene_prompts()
 if len(scenes)!=4: raise ValueError("Exactly four scene prompts are required")
 stamp=datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"); created=[]
 with tempfile.TemporaryDirectory(prefix="daily-broll-") as temp:
  work=Path(temp)
  for i,prompt in enumerate(scenes,1):
   image=fetch_flux_image(prompt,work/f"scene-{i}.png",timeout=12)
   target=pool_dir/f"{stamp}-{i:02d}.mp4"; render_silent_clip(image,target,ffmpeg=ffmpeg); created.append(target)
 prune_pool(pool_dir); return created

def main() -> int:
 clips=generate_daily_clips(); pool=list(Path("data/generated_broll").glob("*.mp4"))
 print(json.dumps({"generated":len(clips),"pool_size":len(pool),"pool_limit":50,"clips":[p.name for p in clips]},indent=2))
 return 0 if len(clips)==4 else 1

if __name__=="__main__": raise SystemExit(main())
