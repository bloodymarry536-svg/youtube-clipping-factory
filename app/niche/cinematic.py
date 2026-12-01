"""Generate moving Vice City-inspired plates with an optional original AI story image fallback."""
from __future__ import annotations
import base64, json, logging, os, re, shutil, subprocess, urllib.request
from pathlib import Path
from urllib.parse import quote, urljoin, urlparse

class CinematicRenderError(RuntimeError):
    pass

VIDEO_EXTS = {".mp4", ".mov", ".mkv", ".webm"}

def _assets(directory: Path | list[Path] | tuple[Path, ...]) -> list[Path]:
    folders = list(directory) if isinstance(directory, (list, tuple)) else [directory]
    clips = []
    for folder in folders:
        folder = Path(folder)
        if not folder.is_dir() or not (folder / "RIGHTS_CONFIRMED.txt").is_file():
            continue
        clips.extend(p for p in folder.iterdir() if p.is_file() and not p.is_symlink() and p.suffix.lower() in VIDEO_EXTS)
    return sorted(set(clips))


def _probe_broll_asset(path: Path, *, ffprobe: str = "ffprobe", timeout: int = 15) -> tuple[bool, str]:
    """Accept readable video assets with a video stream, >0.5s duration and 8-bit 4:2:0 pixels."""
    path = Path(path)
    if not path.is_file() or shutil.which(ffprobe) is None:
        return False, "file or ffprobe is unavailable"
    try:
        result = subprocess.run(
            [ffprobe, "-v", "error", "-show_entries",
             "format=duration:stream=codec_type,duration,pix_fmt",
             "-of", "json", str(path)],
            check=True, capture_output=True, text=True, timeout=timeout,
        )
        payload = json.loads(result.stdout or "{}")
        streams = [item for item in payload.get("streams", []) if item.get("codec_type") == "video"]
        if not streams:
            return False, "no valid video stream"
        stream = streams[0]
        duration = float(stream.get("duration") or payload.get("format", {}).get("duration"))
        if duration <= 0.5:
            return False, f"duration must exceed 0.5s (got {duration:.3f}s)"
        pixel_format = str(stream.get("pix_fmt") or "")
        if pixel_format not in {"yuv420p", "yuvj420p", "nv12", "nv21"}:
            return False, f"incompatible pixel format {pixel_format or 'unknown'}"
        return True, ""
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as exc:
        stderr = getattr(exc, "stderr", "") or str(exc)
        if isinstance(stderr, bytes):
            stderr = stderr.decode("utf-8", "replace")
        return False, str(stderr).strip()[:300] or type(exc).__name__

def _story_prompt(card) -> str:
    title=" ".join(str(card.title).split())[:180]
    summary=" ".join(str(card.summary).split())[:360]
    return (
        "Create one original, premium 9:16 cinematic neon-noir Vice City-inspired environment plate "
        "for a Grand Theft Auto 6 news Short. It must be a fresh fictional scene, not a screenshot, "
        "not copied from any game, film, artist, photograph, logo, character likeness, or existing artwork. "
        "No text, letters, logos, watermarks, UI, recognizable copyrighted characters, or game interface. "
        "Use a vivid Florida coastal metropolis at dusk, art-deco architecture, palm silhouettes, "
        "magenta and cyan neon, wet reflective streets, dramatic cinematic lighting, strong depth, "
        "high visual detail, advertiser-friendly PG-13 atmosphere. Story keywords (for inspiration only): "
        f"{title}. Article context: {summary}. The image should evoke the story without depicting "
        "unverified events or presenting rumors as facts."
    )


def fetch_article_visual(card, output_path: Path, *, timeout: int = 12) -> Path | None:
    """Download a publisher preview only when it is not a Google News logo."""
    from .quality_gate import inspect_image_bytes, reject_google_news_image_url
    page_url = str(card.source_url)
    if urlparse(page_url).scheme != "https" or not urlparse(page_url).hostname:
        return None
    try:
        request = urllib.request.Request(page_url, headers={"User-Agent": "Mozilla/5.0 GTA-NEXT", "Accept": "text/html"})
        with urllib.request.urlopen(request, timeout=timeout) as response:
            if urlparse(response.geturl()).scheme != "https":
                return None
            page = response.read(1500000).decode("utf-8", "replace")
        tags = re.findall(r"<meta\b[^>]*>", page, re.I)
        for tag in tags:
            prop = re.search(r"""(?:property|name)\s*=\s*["'](?:og:image:secure_url|og:image|twitter:image:src|twitter:image)["']""", tag, re.I)
            content = re.search(r"""content\s*=\s*["']([^"']+)["']""", tag, re.I)
            if not prop or not content:
                continue
            image_url = urljoin(page_url, content.group(1).strip())
            if urlparse(image_url).scheme != "https" or reject_google_news_image_url(image_url):
                continue
            req = urllib.request.Request(image_url, headers={"User-Agent": "Mozilla/5.0", "Accept": "image/*"})
            with urllib.request.urlopen(req, timeout=timeout) as response:
                if urlparse(response.geturl()).scheme != "https" or reject_google_news_image_url(response.geturl()):
                    continue
                kind = response.headers.get("Content-Type", "").split(";")[0].lower()
                if kind not in {"image/jpeg", "image/png", "image/webp"}:
                    continue
                data = response.read(12000001)
            if len(data) > 12000000:
                continue
            valid = data.startswith(b"\xff\xd8\xff") or data.startswith(b"\x89PNG\r\n\x1a\n") or (data[:4] == b"RIFF" and data[8:12] == b"WEBP")
            if not valid or not inspect_image_bytes(data,image_url).get("ok"):
                continue
            target = Path(output_path)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            return target
    except Exception:
        return None
    return None


def fetch_article_text(card, *, timeout: int=8, max_chars: int=5000) -> str:
    """Fetch meta description and bounded article/main paragraph text over HTTPS."""
    from html.parser import HTMLParser
    page_url=str(card.source_url)
    if urlparse(page_url).scheme!="https" or not urlparse(page_url).hostname: return card.summary
    class Extractor(HTMLParser):
        def __init__(self):
            super().__init__(convert_charrefs=True); self.skip=0; self.capture=0; self.parts=[]; self.meta=[]
        def handle_starttag(self,tag,attrs):
            a=dict(attrs)
            if tag in {"script","style","nav","footer","header","noscript","svg"}: self.skip+=1
            if tag in {"article","main"}: self.capture+=1
            if tag=="meta" and (a.get("name","").lower() in {"description","twitter:description"} or a.get("property","").lower()=="og:description") and a.get("content"): self.meta.append(a["content"])
        def handle_endtag(self,tag):
            if tag in {"script","style","nav","footer","header","noscript","svg"} and self.skip: self.skip-=1
            if tag in {"article","main"} and self.capture: self.capture-=1
        def handle_data(self,data):
            value=" ".join(data.split())
            if value and not self.skip and (self.capture or len(value)>80): self.parts.append(value)
    try:
        req=urllib.request.Request(page_url,headers={"User-Agent":"Mozilla/5.0 GTA-NEXT","Accept":"text/html"})
        with urllib.request.urlopen(req,timeout=timeout) as response:
            if urlparse(response.geturl()).scheme!="https": return card.summary
            body=response.read(1500000).decode("utf-8","replace")
        parser=Extractor(); parser.feed(body)
        seen=set(); parts=[]
        for raw in [card.summary,*parser.meta,*parser.parts]:
            value=re.sub(r"\s+"," ",raw).strip()
            if len(value)>30 and value.casefold() not in seen: seen.add(value.casefold()); parts.append(value)
        return " ".join(parts)[:max_chars] or card.summary
    except Exception:
        return card.summary

def generate_story_visual(card, output_path: Path, *, timeout: int = 35) -> Path | None:
    """Generate a fresh OpenAI image when configured; return None immediately on unavailable service."""
    api_key=os.environ.get("OPENAI_API_KEY")
    if not api_key:
        return None
    payload=json.dumps({
        "model":os.environ.get("VICE_CITY_IMAGE_MODEL","gpt-image-1"),
        "prompt":_story_prompt(card),
        "size":"1024x1536",
        "quality":"medium",
        "output_format":"png",
    }).encode("utf-8")
    request=urllib.request.Request(
        "https://api.openai.com/v1/images/generations",data=payload,
        headers={"Authorization":f"Bearer {api_key}","Content-Type":"application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request,timeout=timeout) as response:
            data=json.loads(response.read(25_000_000).decode("utf-8"))
        encoded=data["data"][0]["b64_json"]
        image=base64.b64decode(encoded,validate=True)
        if not image.startswith(b"\x89PNG\r\n\x1a\n") or len(image)<8192:
            return None
        from .quality_gate import inspect_image_bytes
        if not inspect_image_bytes(image).get("ok"):
            return None
        output_path=Path(output_path)
        output_path.parent.mkdir(parents=True,exist_ok=True)
        output_path.write_bytes(image)
        return output_path
    except Exception:
        # No provider outage or rate limit should block the render; caller uses the
        # existing animated procedural skyline without waiting on another service.
        Path(output_path).unlink(missing_ok=True)
        return None


HF_MODEL_URL = "https://router.huggingface.co/hf-inference/models/black-forest-labs/FLUX.1-schnell"
_SHOT_TYPES = (
    "wide establishing shot of a neon coastal boulevard at blue hour",
    "intimate street-level shot of rain-slick pavement and glowing art-deco storefronts",
    "dramatic telephoto skyline shot with palms silhouetted against a warm sunset",
    "cinematic waterfront shot with distant towers, reflections, and atmospheric haze",
)


def _hf_story_prompt(card, shot: str) -> str:
    """Build a source-faithful, original FLUX prompt for one distinct story frame."""
    return (
        f"{_story_prompt(card)} Distinct shot: {shot}. Photorealistic live-action cinema, "
        "shot on ARRI Alexa, 85mm f/1.4 lens, shallow depth of field, moody neon Vice City "
        "warm-vs-cool lighting, subtle 35mm film grain, premium high-budget crime-drama "
        "trailer cinematography. Vertical portrait composition 9:16. No text, no lettering. "
        "Keep the same recurring fictional adult leads and setting in every frame when people "
        "are useful to the shot: a woman with shoulder-length dark wavy hair wearing a teal "
        "jacket, and a man with short dark hair wearing a charcoal jacket; keep faces distant "
        "or indistinct and do not imitate any copyrighted character likeness. Preserve their "
        "wardrobe, proportions, the same neon coastal Vice City-inspired skyline, art-deco "
        "waterfront architecture, palms, wet streets, and warm sunset versus cool cyan neon "
        "palette across all four shots. Treat article details as visual inspiration only; "
        "never depict an unverified event as fact."
    )


def _valid_image(data: bytes) -> bool:
    return (
        data.startswith(b"\x89PNG\r\n\x1a\n")
        or data.startswith(b"\xff\xd8\xff")
        or (data[:4] == b"RIFF" and data[8:12] == b"WEBP")
    )


def generate_pollinations_visuals(card, output_dir: Path, *, count: int = 2,
                                  timeout: int = 12, scene_prompts: list[str] | None = None) -> list[Path] | None:
    """Fetch up to sixteen fresh FLUX frames; each request is hard-capped at 12 seconds."""
    count = min(16, max(0, int(count)))
    timeout = min(12, max(1, int(timeout)))
    if count == 0:
        return []
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    generated: list[Path] = []
    seed_base = int.from_bytes(__import__("hashlib").sha256(
        f"{card.id}:{card.published}".encode("utf-8")).digest()[:4], "big")
    try:
        for index in range(count):
            shot = _SHOT_TYPES[index % len(_SHOT_TYPES)]
            story_prompt = scene_prompts[index] if scene_prompts and index < len(scene_prompts) else _hf_story_prompt(card, shot)
            prompt = (f"{story_prompt} {shot}. Photorealistic live-action scene, "
                      "ARRI Alexa 65 camera, 85mm cinema lens, shallow depth of field, "
                      "moody Vice City neon lighting, premium cinematic color grade, "
                      "vertical 9:16 composition, no text, lettering, logos, or watermark.")
            url = ("https://image.pollinations.ai/prompt/" + quote(prompt, safe="") +
                   f"?width=1080&height=1920&model=flux&nologo=true&seed={seed_base + index}")
            request = urllib.request.Request(url, headers={
                "User-Agent": "GTA-NEXT-Shorts/1.0", "Accept": "image/*"})
            with urllib.request.urlopen(request, timeout=timeout) as response:
                image = response.read(20_000_001)
            if len(image) > 20_000_000 or len(image) < 8192 or not _valid_image(image):
                raise ValueError("Pollinations returned an invalid or oversized image.")
            from .quality_gate import inspect_image_bytes
            quality=inspect_image_bytes(image)
            if not quality.get("ok"): raise ValueError("FLUX image failed quality gate: "+quality.get("reason","unknown"))
            suffix = ".png" if image.startswith(b"\x89PNG") else ".jpg" if image.startswith(b"\xff\xd8") else ".webp"
            target = output_dir / f"pollinations-flux-{index + 1}{suffix}"
            target.write_bytes(image)
            generated.append(target)
        return generated
    except Exception:
        for path in generated:
            path.unlink(missing_ok=True)
        return None


def generate_story_visuals(card, output_dir: Path, *, count: int = 2,
                           timeout: int = 12) -> list[Path] | None:
    """Compatibility alias for the zero-key Pollinations FLUX scene generator."""
    return generate_pollinations_visuals(card, output_dir, count=count, timeout=timeout)


def choose_visual_fallback(generated, broll_dir: Path, article_visual: Path | None):
    """Return the ordered source plan: FLUX, licensed B-roll, article preview, skyline."""
    if generated:
        return "hf_flux_story_frames", list(generated)
    clips = _assets(Path(broll_dir))
    if clips:
        return "rights_cleared_broll", clips
    if article_visual and Path(article_visual).is_file():
        return "article_social_preview", [Path(article_visual)]
    return "generated_vice_city_skyline", []

def _draw_procedural_vice_city(path: Path, width: int, height: int, scene: int) -> None:
    """Paint one distinct, detailed original Vice City-inspired vertical scene."""
    import math
    from PIL import Image, ImageDraw, ImageFilter

    palettes = [
        ((255, 112, 132), (34, 42, 105), (0, 222, 239)),
        ((255, 166, 91), (48, 28, 104), (255, 58, 190)),
        ((242, 102, 164), (18, 57, 105), (40, 232, 224)),
        ((255, 195, 112), (46, 30, 91), (255, 75, 153)),
        ((116, 172, 230), (26, 29, 94), (0, 235, 218)),
    ]
    top, bottom, neon = palettes[scene % len(palettes)]
    image = Image.new("RGB", (width, height))
    pixels = image.load()
    for y in range(height):
        t = y / max(1, height - 1)
        wave = 0.5 + 0.5 * math.sin((t * 2.2 + scene * 0.17) * math.pi)
        color = tuple(int(top[k] * (1-t) + bottom[k] * t + wave * (neon[k] - bottom[k]) * 0.10) for k in range(3))
        for x in range(width):
            pixels[x, y] = color
    draw = ImageDraw.Draw(image, "RGB")
    cx = int(width * (0.50 + (scene - 2) * 0.035))
    sun_r = int(min(width, height) * (0.19 if scene % 2 == 0 else 0.16))
    sun = Image.new("RGBA", image.size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(sun)
    for radius, alpha in ((sun_r+22, 35), (sun_r+12, 55), (sun_r, 255)):
        sd.ellipse((cx-radius, int(height*.22)-radius, cx+radius, int(height*.22)+radius),
                   fill=(255, 119, 165, alpha))
    image = Image.alpha_composite(image.convert("RGBA"), sun).convert("RGB")
    draw = ImageDraw.Draw(image)
    # Horizontal synthwave cuts across the glowing sun.
    for band in range(7):
        yy = int(height*.22) + int((band-3) * sun_r * .19)
        draw.rectangle((cx-sun_r, yy, cx+sun_r, yy+max(2,height//260)), fill=bottom)
    # Distant skyline and foreground towers vary in every scene.
    baseline = int(height * (0.64 + (scene % 2) * .025))
    buildings = 13
    for i in range(buildings):
        x0 = int(i * width / buildings) - int(width*.025)
        bw = int(width * (.075 + ((i*7+scene*3)%5)*.012))
        bh = int(height * (.18 + ((i*11+scene*5)%7)*.035))
        y0 = baseline - bh
        fill = (8 + (i*3)%10, 12 + (scene*4)%12, 35 + (i*5)%18)
        draw.rectangle((x0,y0,x0+bw,baseline), fill=fill)
        draw.rectangle((x0,y0,x0+bw,y0+max(2,height//180)), fill=neon)
        cols=max(2,bw//max(4,width//42))
        rows=max(3,bh//max(8,height//95))
        for row in range(rows):
            for col in range(cols):
                if (row*3+col*5+i+scene)%4:
                    wx=x0+int((col+.5)*bw/cols)
                    wy=y0+int((row+.5)*bh/rows)
                    ww=max(1,int(bw/(cols*3)))
                    wh=max(1,int(height/300))
                    color=(255,194,112) if (row+col+i)%2 else (0,222,239)
                    draw.rectangle((wx,wy,wx+ww,wy+wh), fill=color)
    # Palm trunks and fronds at both edges, with scene-specific lean.
    for side in (0,1):
        px=int(width*(.06 if side==0 else .94))
        py=int(height*.78)
        lean=(1 if side==0 else -1) * (scene%3-1) * width*.035
        draw.line((px,py,px+lean,int(height*.37)), fill=(12,18,39), width=max(2,width//95))
        tx,ty=px+lean,int(height*.37)
        for frond in range(7):
            angle=math.pi*(frond/6)
            ex=tx+int(math.cos(angle)*width*.12)*(1 if side==0 else -1)
            ey=ty-int(math.sin(angle)*height*.075)-int(height*.015)
            draw.line((tx,ty,ex,ey), fill=(8,19,38), width=max(2,width//110))
    # Ocean, neon shoreline and broken vertical reflections.
    water_top=int(height*.66)
    draw.rectangle((0,water_top,width,height), fill=(5,20,48))
    draw.line((0,water_top,width,water_top), fill=neon, width=max(2,height//500))
    for i in range(48):
        x=int((i*37+scene*83)%width)
        y=water_top+int((i*19+scene*31)%(height-water_top))
        length=int(width*(.018+((i+scene)%5)*.012))
        color=neon if i%2 else (255,92,176)
        draw.line((x,y,min(width,x+length),y), fill=color, width=max(1,height//700))
    # A foreground boulevard / waterfront promenade adds strong perspective lines.
    horizon=water_top+int(height*.08)
    draw.polygon([(int(width*.34),horizon),(int(width*.66),horizon),(width,height),(0,height)],
                 fill=(7,12,32))
    for lane in range(7):
        x=int(width*(.5+(lane-3)*.08))
        draw.line((width//2,horizon,x,height), fill=(neon if lane%2 else (255,60,170)),
                  width=max(1,width//500))
    glow=image.filter(ImageFilter.GaussianBlur(max(1,width//160)))
    image=Image.blend(image,glow,.18)
    image.save(path, quality=94)


def render_procedural_fallback(output_path: Path, duration: float, *, ffmpeg: str = "ffmpeg",
                               width: int = 1080, height: int = 1920, fps: int = 60,
                               timeout: int = 90) -> Path:
    """Render five distinct Pillow-painted Vice City scenes with a moving Ken Burns camera."""
    if shutil.which(ffmpeg) is None:
        raise CinematicRenderError("FFmpeg is required for the procedural fallback renderer.")
    if duration <= 0 or width <= 0 or height <= 0 or fps <= 0:
        raise CinematicRenderError("Procedural fallback dimensions and duration must be positive.")
    import tempfile
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    partial = output_path.with_name(output_path.stem + ".partial.mp4")
    scene_count = 5
    segment = duration / scene_count
    frames = max(1, int(round(segment * fps)))
    try:
        with tempfile.TemporaryDirectory(prefix="vice-city-scenes-", dir=output_path.parent) as temp:
            temp_dir = Path(temp)
            inputs = [temp_dir / f"scene-{i}.png" for i in range(scene_count)]
            for index, image_path in enumerate(inputs):
                _draw_procedural_vice_city(image_path, width, height, index)
            command = [ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "error", "-y"]
            for image_path in inputs:
                command += ["-loop", "1", "-framerate", str(fps), "-t", f"{segment:.6f}", "-i", str(image_path)]
            filters = []
            labels = []
            for index in range(scene_count):
                label=f"scene{index}"
                filters.append(
                    f"[{index}:v]zoompan=z='min(zoom+0.0007,1.08)':"
                    f"x='iw/2-(iw/zoom/2)+{(index-2)*5}*sin(on/45)':"
                    f"y='ih/2-(ih/zoom/2)+{(2-index)*4}*sin(on/55)':"
                    f"d=1:s={width}x{height}:fps={fps},setsar=1,format=yuv420p[{label}]"
                )
                labels.append(f"[{label}]")
            filters.append("".join(labels) + f"concat=n={scene_count}:v=1:a=0,format=yuv420p[outv]")
            command += ["-filter_complex", ";".join(filters), "-map", "[outv]",
                        "-an", "-t", f"{duration:.3f}", "-r", str(fps),
                        "-c:v", "libx264", "-preset", "veryfast", "-pix_fmt", "yuv420p",
                        "-movflags", "+faststart", str(partial)]
            subprocess.run(command, check=True, capture_output=True, text=True, timeout=timeout)
        if not partial.is_file() or partial.stat().st_size < 1024:
            raise CinematicRenderError("FFmpeg did not produce a usable multi-scene procedural fallback MP4.")
        partial.replace(output_path)
        return output_path
    except subprocess.CalledProcessError as exc:
        stderr = exc.stderr or exc.stdout or str(exc)
        if isinstance(stderr, bytes):
            stderr = stderr.decode("utf-8", "replace")
        logger = logging.getLogger(__name__)
        logger.error("Procedural fallback FFmpeg stderr: %s", str(stderr).strip()[-1500:])
        logger.error("Procedural fallback FFmpeg command: %s", command)
        partial.unlink(missing_ok=True)
        raise CinematicRenderError("Procedural fallback FFmpeg render failed: " + str(stderr).strip()[-1500:]) from exc
    except (OSError, subprocess.SubprocessError) as exc:
        partial.unlink(missing_ok=True)
        raise CinematicRenderError(f"Procedural fallback FFmpeg render failed: {exc}") from exc


def _fallback_layers(width: int, height: int, index: int) -> str:
    """A layered retro-futurist skyline, striped sunset and perspective neon floor."""
    layers = [
        "geq=r='28+42*(1-Y/H)+18*sin(T*0.35)':g='5+8*(1-Y/H)+5*sin(T*0.25)':b='48+42*(1-X/W)+18*(1-Y/H)'",
        "drawbox=x=0:y=ih*0.53:w=iw:h=ih*0.47:color=0x080b27@0.94:t=fill",
    ]
    sun_y = int(height * 0.37)
    for j, (offset, width_frac) in enumerate([
        (-88,.22),(-72,.31),(-56,.38),(-40,.43),(-24,.47),(-8,.49),
        (8,.49),(24,.46),(40,.41),(56,.34),(72,.24)
    ]):
        y = sun_y + offset
        w = int(width * width_frac)
        layers.append(f"drawbox=x=(iw-{w})/2:y={y}:w={w}:h=8:color=0xff4fa3@0.88:t=fill")
    buildings = [
        (.00,.12,.26),(.10,.10,.34),(.20,.13,.23),(.32,.09,.39),
        (.42,.11,.29),(.54,.12,.36),(.66,.10,.25),(.75,.13,.33),(.88,.12,.28)
    ]
    for j,(x,w,h) in enumerate(buildings):
        xx, ww, hh = int(width*x), int(width*w), int(height*h)
        yy = int(height*.59)-hh
        layers.append(f"drawbox=x={xx}:y={yy}:w={ww}:h={hh}:color=0x090c25@0.98:t=fill")
        layers.append(f"drawbox=x={xx}:y={yy}:w={ww}:h=4:color=0x{'ff35c8' if j%2==0 else '00dcff'}@0.9:t=fill")
        for k in range(1,4):
            wx = xx + int(ww*.18)
            wy = yy + int(hh*(.18*k))
            layers.append(f"drawbox=x={wx}:y={wy}:w={max(4,int(ww*.13))}:h=9:color=0x00dfff@0.52:t=fill")
            layers.append(f"drawbox=x={xx+int(ww*.62)}:y={wy}:w={max(4,int(ww*.13))}:h=9:color=0xff35c8@0.48:t=fill")
    layers += [
        "drawbox=x=0:y=ih*0.595:w=iw:h=4:color=0xff39c9@0.9:t=fill",
        "drawgrid=width=90:height=70:thickness=2:color=0xff35c8@0.38",
        "drawbox=x='mod(t*260,iw)':y=ih*0.72:w=iw*0.19:h=7:color=0x00eaff@0.78:t=fill",
        "drawbox=x='mod(iw-t*190,iw)':y=ih*0.87:w=iw*0.14:h=5:color=0xff35c8@0.78:t=fill",
        "drawbox=x=0:y=ih*0.94:w=iw:h=3:color=0x00eaff@0.7:t=fill",
    ]
    overlays=[
      "drawbox=x=iw*0.08:y=ih*0.68:w=iw*0.84:h=ih*0.32:color=0x07101f@0.96:t=fill",
      "drawbox=x=iw*0.42:y=ih*0.48:w=iw*0.16:h=ih*0.52:color=0x101626:t=fill,drawbox=x=iw*0.49:y=ih*0.50:w=iw*0.02:h=ih*0.50:color=0xffd34e@0.9:t=fill",
      "drawbox=x=iw*0.15:y=ih*0.72:w=iw*0.70:h=ih*0.16:color=0x090f20:t=fill,drawbox=x=iw*0.24:y=ih*0.68:w=iw*0.18:h=0.035*ih:color=0x00eaff@0.95:t=fill",
      "drawbox=x=0:y=ih*0.78:w=iw:h=ih*0.22:color=0x061d2c:t=fill,drawbox=x=iw*0.08:y=ih*0.52:w=iw*0.84:h=7:color=0x00eaff@0.95:t=fill",
      "drawbox=x=iw*0.18:y=ih*0.50:w=iw*0.64:h=ih*0.38:color=0x080b18:t=fill,drawbox=x=iw*0.28:y=ih*0.62:w=iw*0.44:h=ih*0.06:color=0xffb52e@0.9:t=fill",
      "drawbox=x=iw*0.48:y=ih*0.12:w=iw*0.04:h=ih*0.72:color=0x11162a:t=fill,drawbox=x=iw*0.30:y=ih*0.28:w=iw*0.40:h=7:color=0x00eaff@0.95:t=fill"
    ]
    shot=int(index)
    marker_x=int(width*(0.04+(shot%19)*0.045))
    marker_y=int(height*(0.42+(shot%7)*0.045))
    marker_w=int(width*(0.04+(shot%3)*0.02))
    marker_h=max(6,int(height*0.012))
    marker_color=("ff35c8","00eaff","ffd34e")[shot%3]
    shot_marker=f"drawbox=x={marker_x}:y={marker_y}:w={marker_w}:h={marker_h}:color=0x{marker_color}@0.92:t=fill"
    return ",".join(layers+[overlays[shot%6],shot_marker])

def beat_punch_zoom_expression(fps: int, bpm: int) -> str:
    """Pulse from 1.0x to 1.14x once every four FluidSynth beats."""
    bpm=max(1,int(bpm))
    frames_per_punch=float(fps)*4.0*60.0/bpm
    return f"1+0.07*(1-cos(2*PI*mod(on/{frames_per_punch:.4f},1)))"


_CHAPTER_BADGES=("3 WILD CLUES","THE BIG QUESTION","THE REAL TWIST","GAME CHANGER")


def chapter_badge_filter(index: int) -> str:
    """Place a restrained neon chapter pill in the top safe zone, clear of center captions."""
    label=_CHAPTER_BADGES[index % len(_CHAPTER_BADGES)]
    return (f"drawtext=font='DejaVu Sans':text='{label}':fontcolor=white:fontsize=36:"
            "box=1:boxcolor=0x071323@0.78:boxborderw=16:"
            "shadowcolor=0x00E5FF@0.35:shadowx=0:shadowy=0:"
            "x=(w-text_w)/2:y=180")


def split_scenes_into_visual_shots(scenes: list[dict], target_seconds: float = 2.0) -> list[dict]:
    """Split four narrative beats into evenly timed ~2s visual shots without changing total runtime."""
    if target_seconds <= 0 or not scenes:
        raise ValueError("Visual shot timing requires scenes and a positive target.")
    durations=[float(scene["duration"]) for scene in scenes]
    total=sum(durations)
    shot_count=max(len(scenes),int(total/target_seconds+0.5))
    exact=[duration/total*shot_count for duration in durations]
    counts=[max(1,int(value)) for value in exact]
    while sum(counts)<shot_count:
        index=max(range(len(exact)),key=lambda i:exact[i]-counts[i])
        counts[index]+=1
    while sum(counts)>shot_count:
        candidates=[i for i,count in enumerate(counts) if count>1]
        index=min(candidates,key=lambda i:exact[i]-counts[i])
        counts[index]-=1
    shots=[]
    for beat_index,(duration,count) in enumerate(zip(durations,counts)):
        segment=duration/count
        for _ in range(count):
            shots.append({"beat_index":beat_index,"duration":segment})
    return shots


def fresh_broll_plan(scene_count: int, generated_clips: list[Path],
                     flux_frames: list[Path], veo_clips: list[Path]) -> list[tuple[str, Path]]:
    """Interleave 70% newest generated/FLUX visuals with 30% licensed Veo clips."""
    if scene_count <= 0:
        return []
    generated=sorted((Path(p) for p in generated_clips),
                     key=lambda p:(p.stat().st_mtime_ns if p.exists() else 0,p.name),reverse=True)
    flux=[Path(p) for p in flux_frames]
    veo=[Path(p) for p in veo_clips]
    fresh=[]
    seen=set()
    for kind,paths in (("flux",flux),("generated_broll",generated)):
        for path in paths:
            try: digest=__import__("hashlib").sha256(Path(path).read_bytes()).hexdigest()
            except OSError: continue
            if digest not in seen: seen.add(digest);fresh.append((kind,Path(path)))
    # A provider outage must not block a Short: render_cinematic has an original,
    # animated procedural skyline for this source kind. Count it as fresh motion so
    # the 70/30 policy can still be met when licensed Veo clips are available.
    if not fresh:
        fresh=[("procedural",Path("."))]
    fresh_target=int(scene_count*0.70+0.5)
    if not fresh:
        fresh_target=0
    veo_target=scene_count-fresh_target if veo else 0
    if not veo:
        fresh_target=scene_count
    veo_slots={int((index+1)*scene_count/(veo_target+1))
               for index in range(veo_target)}
    plan=[]
    fresh_index=veo_index=0
    for scene_index in range(scene_count):
        if scene_index in veo_slots and veo:
            plan.append(("veo",veo[veo_index%len(veo)])); veo_index+=1
        elif fresh_index < len(fresh):
            plan.append(fresh[fresh_index]);fresh_index+=1
        else:
            plan.append(("procedural",Path(".")))
    return plan


def xfade_filter_chain(labels: list[str], durations: list[float],
                       transition_seconds: float = 0.18) -> tuple[list[str], str]:
    """Build duration-preserving directional wipe/zoom-dissolve transitions."""
    if not labels or len(labels)!=len(durations):
        raise ValueError("Xfade labels and durations must be non-empty and aligned.")
    if len(labels)==1:
        return [],labels[0]
    transitions=("wipeleft","wiperight","zoomin")
    filters=[]
    current=labels[0]
    elapsed=float(durations[0])
    for index,label in enumerate(labels[1:],1):
        output=f"[xfade{index}]"
        transition=transitions[(index-1)%len(transitions)]
        filters.append(
            f"{current}{label}xfade=transition={transition}:"
            f"duration={transition_seconds:.3f}:offset={elapsed:.3f}{output}"
        )
        current=output
        elapsed+=float(durations[index])
    return filters,current


def render_cinematic(script_path: Path, output_path: Path, *, broll_dir: Path = Path("assets/broll"),
                     generated_broll_dir: Path = Path("data/generated_broll"),
                     ai_image_path: Path | list[Path] | None = None,
                     article_image_path: Path | None = None, beat_bpm: int = 136,
                     ffmpeg: str = "ffmpeg", timeout: int = 360) -> Path:
    """Render four moving 1080x1920/60fps beats with beat punches and seamless xfade transitions."""
    if shutil.which(ffmpeg) is None:
        raise CinematicRenderError("FFmpeg is required for the cinematic renderer.")
    try:
        data=json.loads(Path(script_path).read_text(encoding="utf-8"))
        scenes=data["scenes"]
        width,height,fps=int(data.get("width",1080)),int(data.get("height",1920)),int(data.get("fps",60))
        if not isinstance(scenes,list) or len(scenes)!=4:
            raise ValueError("Story Shorts require exactly four cinematic scenes.")
        if width!=1080 or height!=1920 or fps!=60:
            raise ValueError("Pro Retention Editor output must be 1080x1920 at 60fps.")
        durations=[float(scene["duration"]) for scene in scenes]
        total=sum(durations)
        if not 30.0<=total<=38.0 or any(not 7.0<=d<=10.0 for d in durations):
            raise ValueError("Story Shorts require four cuts totaling 30-38 seconds.")
    except (OSError,KeyError,TypeError,ValueError,json.JSONDecodeError) as exc:
        raise CinematicRenderError(f"Invalid cinematic scene script: {exc}") from exc

    logger = logging.getLogger(__name__)
    veo_clips=_assets(broll_dir)
    generated_clips=_assets(generated_broll_dir)
    logger.info("Cinematic visual inputs: local_broll=%d generated_broll=%d",
                len(veo_clips), len(generated_clips))
    for clip in veo_clips:
        logger.info("Cinematic local B-roll candidate: %s", clip)
    ai_images=([Path(p) for p in ai_image_path if Path(p).is_file()]
               if isinstance(ai_image_path,(list,tuple))
               else [Path(ai_image_path)] if ai_image_path and Path(ai_image_path).is_file() else [])
    article_image=Path(article_image_path) if article_image_path and Path(article_image_path).is_file() else None
    shots=split_scenes_into_visual_shots(scenes,2.0)
    plan=fresh_broll_plan(len(shots),generated_clips,ai_images,veo_clips)
    plan_counts={kind:sum(1 for source_kind,_ in plan if source_kind==kind)
                 for kind in sorted({source_kind for source_kind,_ in plan})}
    logger.info("Cinematic visual plan: shots=%d source_counts=%s", len(shots), plan_counts)
    for shot_index,(source_kind,asset) in enumerate(plan, start=1):
        if source_kind in {"generated_broll","veo"}:
            logger.info("Cinematic shot %02d uses %s clip: %s", shot_index, source_kind, asset)
    transition=0.18
    punch=beat_punch_zoom_expression(fps,beat_bpm)
    output_path=Path(output_path); output_path.parent.mkdir(parents=True,exist_ok=True)
    partial=output_path.with_name(output_path.stem+".partial.mp4")
    import tempfile
    procedural_dir=Path(tempfile.mkdtemp(prefix="vice-city-render-scenes-",dir=output_path.parent))
    procedural_frames=[]
    try:
        for scene_index in range(5):
            frame=procedural_dir/f"scene-{scene_index}.png"
            _draw_procedural_vice_city(frame,width,height,scene_index)
            procedural_frames.append(frame)
    except Exception:
        shutil.rmtree(procedural_dir,ignore_errors=True)
        raise

    def build_command(render_plan):
        cmd=[ffmpeg,"-nostdin","-hide_banner","-loglevel","error","-y"]
        filters=[]
        labels=[]
        for index,shot in enumerate(shots):
            beat_index=int(shot["beat_index"])
            duration=float(shot["duration"])
            input_duration=duration+(transition if index<len(shots)-1 else 0.0)
            source_kind,asset=render_plan[index] if index<len(render_plan) else ("procedural",Path("."))
            if source_kind in {"generated_broll","veo"} and asset is not None:
                cmd += ["-stream_loop","-1","-t",f"{input_duration:.3f}","-i",str(asset)]
                base_filter=(f"[{index}:v]scale={width}:{height}:force_original_aspect_ratio=increase,"
                             f"crop={width}:{height},setsar=1,fps={fps},"
                             "colorbalance=rs=0.10:gs=-0.025:bs=0.12,"
                             "eq=saturation=1.30:contrast=1.08:brightness=0.02")
            elif source_kind=="flux" and asset is not None:
                cmd += ["-loop","1","-t",f"{input_duration:.3f}","-i",str(asset)]
                base_filter=(f"[{index}:v]scale={width}:{height}:force_original_aspect_ratio=increase,"
                             f"crop={width}:{height},setsar=1,fps={fps},"
                             "colorbalance=rs=0.10:gs=-0.025:bs=0.12,"
                             "eq=saturation=1.35:contrast=1.10:brightness=0.02")
            else:
                frame=procedural_frames[index%len(procedural_frames)]
                cmd += ["-loop","1","-framerate",str(fps),"-t",f"{input_duration:.3f}","-i",str(frame)]
                base_filter=(f"[{index}:v]scale={width}:{height}:flags=lanczos,"
                             f"setsar=1,fps={fps},"
                             "colorbalance=rs=0.10:gs=-0.025:bs=0.12,"
                             "eq=saturation=1.35:contrast=1.10:brightness=0.02")
            accent="ff35c8" if beat_index%2==0 else "00eaff"
            badge=chapter_badge_filter(beat_index)
            filters.append(
                base_filter+","
                f"zoompan=z='{punch}':"
                f"x='iw/2-(iw/zoom/2)+sin(on/9)*3':"
                f"y='ih/2-(ih/zoom/2)+cos(on/11)*3':"
                f"d=1:s={width}x{height}:fps={fps},"
                f"{badge},"
                f"drawbox=x=0:y=ih*0.16:w=iw*0.16:h=5:color=0x{accent}@0.75:t=fill,"
                "noise=alls=6:allf=t+u,vignette=PI/5,"
                "setpts=PTS-STARTPTS,format=yuv420p,settb=AVTB"
                f"[v{index}]"
            )
            labels.append(f"[v{index}]")
        xfade_filters,final_label=xfade_filter_chain(labels,[shot["duration"] for shot in shots],transition)
        filters.extend(xfade_filters)
        filters.append(f"{final_label}trim=duration={total:.3f},setpts=PTS-STARTPTS,format=yuv420p[vout]")
        cmd += ["-filter_complex",";".join(filters),"-map","[vout]","-an",
                "-t",f"{total:.3f}","-c:v","libx264","-preset","veryfast",
                "-crf","19","-pix_fmt","yuv420p","-r","60","-movflags","+faststart",
                "-f","mp4",str(partial)]
        return cmd

    # Probe each MP4 before it enters the filtergraph; bad cache assets become lavfi shots.
    probe_cache={}
    validated_plan=[]
    for kind,asset in plan:
        if kind in {"generated_broll","veo"} and asset is not None:
            key=str(Path(asset))
            if key not in probe_cache:
                probe_cache[key]=_probe_broll_asset(Path(asset))
            valid,reason=probe_cache[key]
            if not valid:
                logger.warning("Skipping unreadable/incompatible B-roll %s: %s; using procedural frame",
                               asset,reason)
                validated_plan.append(("procedural",Path(".")))
                continue
        validated_plan.append((kind,asset))

    try:
        cmd=build_command(validated_plan)
        try:
            subprocess.run(cmd,check=True,capture_output=True,text=True,timeout=timeout)
        except subprocess.CalledProcessError as exc:
            stderr=exc.stderr or exc.stdout or str(exc)
            if isinstance(stderr,bytes):
                stderr=stderr.decode("utf-8","replace")
            logger.error("Cinematic FFmpeg stderr: %s",str(stderr).strip()[-1500:])
            logger.error("Cinematic FFmpeg command: %s",cmd)
            if not any(kind in {"generated_broll","veo"} for kind,_ in validated_plan):
                raise
            fallback_plan=[("procedural",Path(".")) if kind in {"generated_broll","veo"} else (kind,asset)
                           for kind,asset in validated_plan]
            partial.unlink(missing_ok=True)
            cmd=build_command(fallback_plan)
            try:
                subprocess.run(cmd,check=True,capture_output=True,text=True,timeout=timeout)
                logger.warning("Cinematic render recovered using procedural frames after B-roll FFmpeg failure.")
            except subprocess.CalledProcessError as fallback_exc:
                fallback_stderr=fallback_exc.stderr or fallback_exc.stdout or str(fallback_exc)
                if isinstance(fallback_stderr,bytes):
                    fallback_stderr=fallback_stderr.decode("utf-8","replace")
                logger.error("Cinematic fallback FFmpeg stderr: %s",str(fallback_stderr).strip()[-1500:])
                logger.error("Cinematic fallback FFmpeg command: %s",cmd)
                raise CinematicRenderError(
                    "Cinematic FFmpeg render failed even with procedural fallback: "
                    + str(fallback_stderr).strip()[-3000:]
                ) from fallback_exc
        if not partial.is_file() or partial.stat().st_size<1024:
            raise CinematicRenderError("FFmpeg did not produce a usable cinematic MP4.")
        partial.replace(output_path)
    except (OSError,subprocess.SubprocessError) as exc:
        partial.unlink(missing_ok=True)
        if isinstance(exc, subprocess.TimeoutExpired):
            logger.error("Cinematic FFmpeg timed out after %ss with %d shots; B-roll plan=%s",
                         timeout, len(shots), plan_counts)
            raise CinematicRenderError(
                f"Cinematic FFmpeg timed out after {timeout}s with {len(shots)} shots; "
                f"local B-roll clips discovered={len(veo_clips)}."
            ) from exc
        stderr=getattr(exc,"stderr","") or str(exc)
        if isinstance(stderr,bytes):
            stderr=stderr.decode("utf-8","replace")
        raise CinematicRenderError(f"Cinematic FFmpeg render failed: {str(stderr).strip()[-3000:]}") from exc
    except CinematicRenderError:
        partial.unlink(missing_ok=True)
        raise
    finally:
        shutil.rmtree(procedural_dir,ignore_errors=True)
    return output_path
