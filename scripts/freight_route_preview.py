"""Render the original Cluckin' Bell Farm Raid route diagram for editorial review."""
import argparse
from pathlib import Path
import subprocess

from PIL import Image, ImageDraw, ImageFont


SIZE = (540, 960)
FPS = 30
SECONDS = 6
RAIL_X = 105
STOPS = (354, 500, 646)
LABELS = ("Take the train", "Follow the tracks", "Reach the factory")
ACCENT = "#f6bd65"
BACKGROUND = "#101821"


def frame(seconds, font_dir):
    image = Image.new("RGB", SIZE, BACKGROUND)
    draw = ImageDraw.Draw(image)

    def label(x, y, text, size, fill, *, bold=False):
        filename = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
        font = ImageFont.truetype(str(font_dir / filename), size)
        draw.text((x, y), text, font=font, fill=fill)

    draw.rounded_rectangle((44, 145, 240, 180), radius=9, fill="#27323c")
    label(55, 154, "MISSION DIAGRAM", 17, ACCENT, bold=True)
    label(44, 204, "The rail approach", 43, "#ffffff", bold=True)
    label(46, 263, "Cluckin’ Bell Farm Raid", 25, "#b9c9d5")
    draw.rounded_rectangle((44, 312, 476, 728), radius=24, fill="#182530", outline="#304653", width=2)
    for y in range(STOPS[0], STOPS[-1] + 1, 15):
        draw.line((RAIL_X - 15, y, RAIL_X + 15, y), fill="#485865", width=3)
    for x in (RAIL_X - 9, RAIL_X + 9):
        draw.line((x, STOPS[0], x, STOPS[-1]), fill="#8297a6", width=3)
    # Hold each beat before moving, and hold the payoff through the final frame.
    position = min(2, seconds / 1.78)
    index = min(1, int(position))
    progress = max(0.0, min(1.0, (position - index - 0.4) / 0.6))
    y = round(STOPS[index] + (STOPS[index + 1] - STOPS[index]) * progress)
    for stop, title in zip(STOPS, LABELS):
        done = stop <= y
        color = ACCENT if done else "#8297a6"
        draw.ellipse((RAIL_X - 6, stop - 6, RAIL_X + 6, stop + 6), fill=color)
        label(147, stop - 17, title, 27, "#ffffff" if done else "#a5b5c1", bold=True)
    draw.rounded_rectangle((RAIL_X - 13, y - 19, RAIL_X + 13, y + 19), radius=7, fill=ACCENT)
    draw.rounded_rectangle((RAIL_X - 8, y + 5, RAIL_X + 8, y + 12), radius=2, fill=BACKGROUND)
    label(46, 760, "Sequence only · not to scale", 21, "#b9c9d5")
    return image


def render(output, font_dir):
    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-f", "rawvideo",
        "-pixel_format", "rgb24", "-video_size", "540x960", "-framerate", str(FPS),
        "-i", "-", "-an", "-c:v", "libx264", "-threads", "2", "-pix_fmt", "yuv420p",
        "-movflags", "+faststart", str(output),
    ]
    with subprocess.Popen(cmd, stdin=subprocess.PIPE) as process:
        with process.stdin:
            for number in range(FPS * SECONDS):
                process.stdin.write(frame(number / FPS, font_dir).tobytes())
        if process.wait():
            raise subprocess.CalledProcessError(process.returncode, cmd)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--font-dir", type=Path, default=Path("/usr/share/fonts/truetype/dejavu"))
    args = parser.parse_args()
    render(args.output, args.font_dir)
