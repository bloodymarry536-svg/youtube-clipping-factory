# GTA NEXT Creative Renderer

A standalone source-independent renderer that turns JSON scene scripts into original vertical MP4s using FFmpeg-generated backgrounds, bold typography, neon HUD framing, a brief scene-impact flash, a moving accent scan sweep and smooth fades. It never downloads or embeds gameplay, trailers, logos, music or third-party assets.

## Requirements
- Python standard library only
- FFmpeg with color, drawbox, drawtext, fade, concat and libx264
- ffprobe is recommended for independent output inspection

## Run
python -c "from app.creative_renderer import render_script; render_script('scenes/sample_gta_next.json', 'output/sample.mp4')"

## Scene format
Each scene supplies text, duration (0.5-12 seconds), and optional six-digit hex background/accent colors. Total runtime is capped at 60 seconds. Defaults are 1080x1920 at 30 fps. Tests use a smaller even 9:16 frame.

Optional audio must be operator-supplied with audio_authorized=true and audio_path. The renderer never fetches audio and does not independently establish rights. Do not use GTA soundtrack/radio or unlicensed music.

## Safety / limitations
- Output is original typography/motion graphics, not gameplay.
- Motion is intentionally conservative: the sweep uses a simple time-based drawbox expression. Complex zoompan/noise/vignette filter chains are avoided because they destabilised earlier hosted FFmpeg runs.
- No gameplay or licensed assets are embedded. No automatic publishing, quality approval or connection to the upload pipeline.
- Review output manually before any publishing decision.
