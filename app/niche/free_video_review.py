"""Generate one missing fiction shot on an anonymous ZeroGPU Space, for review only."""
import hashlib
import json
import re
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

SPACE = "https://lightricks-ltx-video-distilled.hf.space"
CALL = SPACE + "/gradio_api/call/text_to_video"
MAX_VIDEO = 16 * 1024 * 1024
LICENSE = "https://huggingface.co/Lightricks/LTX-Video/blob/main/LTX-Video-Open-Weights-License-0.X.txt"

# Only these public, single-action directions leave the runner. No scripts,
# Drive files, private reference frames, account tokens or user data are sent.
STYLE = " Photorealistic, vertical, one uninterrupted shot. No captions, logos or HUD."
SHOTS = (
    ("wheel|tire", "First person looking down between my forearms. My black gloves grip the rim of one upright car wheel in a wet brick alley. I pull the wheel up to my chest. My hands and the wheel remain visible in the lower half of my view until the end. Red and blue reflections sweep the wet ground."),
    ("wrench", "Mechanic's first person view over an open engine bay at night. One chrome wrench on the dark engine slowly begins to glow turquoise, casting green light across the nearby metal. Subtle breathing motion."),
    ("backfires?|engine", "Driver's first person view inside a parked car in a dim garage. The dashboard lights flicker and go dark as the engine shudders. Steering wheel in foreground."),
    ("three wheels|wheels", "Ground level view along a red sedan on a jack in a neon alley. The camera slowly moves closer to the exposed front brake rotor where a wheel is missing."),
    ("confiscates?", "Driver’s eye view through an open side window at night. A uniformed police officer takes a scuffed brown wallet from my hand and steps back smiling."),
    ("wallet", "Close view of a uniformed patrol officer's hand passing a worn brown leather wallet through an open car window. Streetlights reflect on the door."),
    ("cruiser|cop", "First person view jogging behind a slow police cruiser on a wet palm lined street. The cruiser pulls away under flashing lights."),
    ("cash|lunch", "First person view at a sidewalk food stand, a hand sets a folded banknote beside a wrapped sandwich on the metal counter."),
    ("tow truck", "From a sidewalk at dusk, a tow truck slowly pulls a dented sedan along a palm lined road. Natural handheld tracking."),
    ("repair credit|damage report", "First person view of my hands unfolding a crumpled repair invoice. A small diagram on the page shows a dented sedan. I trace the marked dent with one finger. The tow truck recedes in the background."),
    ("receipt", "A crumpled white receipt caught in the window of a moving tow truck flutters in the wind. Close view from beside the truck."),
    ("deposits", "From my front steps at dusk, a tow truck gently lowers a polished sedan onto my driveway. The truck’s amber lights flash."),
    ("rolls off", "Eye level view of a small BMX bicycle rolling off an ambulance bumper onto the pavement beside a plaster cast. Camera follows the falling bike."),
    ("spare stretcher", "First person looking down from a rolling ambulance stretcher rushing along a quiet coastal road at dusk. White sneakers in foreground."),
    ("stretcher", "Eye level view of paramedics rolling a stretcher down the ramp of a parked ambulance, tropical city street at dusk."),
    ("ambulance|bike|bmx", "A white ambulance with a small BMX bicycle caught on its rear bumper drives away on a coastal boulevard. Follow from behind."),
    ("finally parks", "Pilot's first person view looking through the helicopter windshield. A painted rooftop landing circle draws closer and stops as we land in warm light."),
    ("collective", "Pilot's first person view over the helicopter controls. The helicopter slowly rises above a rooftop landing circle below, coastal city at sunset."),
    ("switch", "Pilot's first person view inside a helicopter cockpit. One gloved thumb presses a small black switch on the control stick. The illuminated city is visible through the windshield."),
    ("helicopter|chopper|helipad|skids", "Street level first person view tilting upward to follow a single helicopter rising above a rooftop helipad. Spinning rotor, warm evening light, coastal skyline."),
    ("ceiling", "First person view. A narrow flashlight beam climbs a damp wall to reveal a strange shadow moving across the ceiling of an abandoned apartment."),
    ("flashlight|investigator", "First person view sweeping a flashlight across a dark hallway inside an abandoned apartment. Realistic hand movement and damp concrete walls."),
    ("fleeing", "Over-the-shoulder chase camera following an adult in a black jacket with VISHAL KANGDA embroidered across the back. The camera glides up beside his head into his view down a neon alley in the rain."),
    ("fled|flees|alley", "First person view running down a narrow wet neon alley, a long shadow slides across the brick wall. Natural head movement."),
)


def direction(row):
    if (not isinstance(row, dict) or row.get("review_required") is not True
            or not isinstance(row.get("story_id"), str)
            or not re.fullmatch(r"[a-f0-9]{24}", row["story_id"])
            or type(row.get("beat")) is not int or row["beat"] not in range(1, 5)):
        return None
    if row.get("reason") == "trend_insert_unverified":
        from .trend_clues import INSERTS
        motif = row.get("motif")
        if row["beat"] == 2 and isinstance(motif, str) and motif in INSERTS:
            return INSERTS[motif] + STYLE
        return None
    if row.get("reason") != "selector_hold_unverified":
        return None
    action = str(row.get("prompt", "")).partition("Show this visible action: ")[2]
    action = action.partition(" Keep subject")[0].lower()
    for pattern, shot in SHOTS:
        if re.search(r"\b(?:" + pattern + r")\b", action):
            return shot + STYLE
    return None


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def request(url, limit, payload=None):
    # No auth, cookies, paid endpoint, redirects, automatic retries or model fallback.
    body = json.dumps(payload).encode() if payload is not None else None
    req = Request(url, data=body, headers={"Content-Type": "application/json"} if body else {})
    with build_opener(NoRedirect()).open(req, timeout=95) as response:
        data = response.read(limit + 1)
    if not data or len(data) > limit:
        raise ValueError("invalid response length")
    return data


def submit(prompt):
    params = [prompt, "distorted, blurry, cuts, subtitles, duplicate objects",
              None, None, 1024, 576, "text-to-video", 4.0, 9, 42, True, 1, True]
    event = json.loads(request(CALL, 4096, {"data": params}))["event_id"]
    if not re.fullmatch("[a-zA-Z0-9-]{1,80}", event):
        raise ValueError("invalid generation ID")
    stream = request(CALL + "/" + event, 65536).decode().replace("\r\n", "\n")
    for block in stream.split("\n\n"):
        if block.startswith("event: complete\ndata: "):
            result = json.loads(block.partition("data: ")[2])
            url = result[0]["video"]["url"]
            parts = urlsplit(url)
            if (parts.scheme != "https" or parts.netloc != urlsplit(SPACE).netloc
                    or not re.fullmatch(r"/gradio_api/file=/tmp/gradio/[a-f0-9]+/[\w-]+\.mp4", parts.path)
                    or parts.query or parts.fragment):
                raise ValueError("unexpected media source")
            return request(url, MAX_VIDEO), int(result[1])
    raise RuntimeError("free provider unavailable or quota exhausted")


def verify(path):
    # Force a local MP4 input and sample decoded motion. These checks do not
    # establish subject accuracy, permissions or eligibility for public release.
    local = ["-v", "error", "-protocol_whitelist", "file", "-f", "mov", "-i", str(path)]
    info = json.loads(subprocess.check_output(
        ["ffprobe", *local, "-show_entries", "stream=codec_type,codec_name,width,height,duration",
         "-of", "json"], timeout=12))["streams"]
    if len(info) != 1 or info[0]["codec_type"] != "video" or info[0]["codec_name"] != "h264":
        raise ValueError("expected a single silent H.264 stream")
    track = info[0]
    duration = float(track["duration"])
    if (track["width"], track["height"]) != (576, 1024) or not 3.6 <= duration <= 4.4:
        raise ValueError("wrong format or duration")
    frames = subprocess.check_output(
        ["ffmpeg", "-nostdin", "-xerror", *local, "-t", "4.4", "-vf", "fps=4,scale=36:64,format=gray",
         "-frames:v", "18", "-f", "rawvideo", "-"], timeout=20)
    n = 36 * 64
    samples = [frames[i:i+n] for i in range(0, len(frames), n)]
    change = [sum(abs(x-y) for x, y in zip(a, b))/n for a, b in zip(samples, samples[1:])]
    if len(samples) < 14 or sum(v > 1.0 for v in change) < 5 or max(change[-4:]) < 1:
        raise ValueError("too little decoded motion")
    return duration


def generate(row, out):
    prompt = direction(row)
    if not prompt:
        raise ValueError("no supported review request")
    data, seed = submit(prompt)
    out.mkdir(exist_ok=True, parents=True)
    name = f"{row['story_id']}-beat-{row['beat']}.mp4"
    with tempfile.TemporaryDirectory(dir=out) as temp:
        clip = Path(temp)/name
        clip.write_bytes(data)
        seconds = verify(clip)
        report = dict(story_id=row["story_id"], beat=row["beat"], filename=name, prompt=prompt,
                      source=SPACE, license_reference=LICENSE, seed=seed, seconds=seconds,
                      sha256=hashlib.sha256(data).hexdigest(), review_required=True,
                      visual_match_verified=False, rights_approved=False, publishable=False,
                      screening={"status": "hold_unchecked"})
        clip.replace(out/name)
        (out/"review.json").write_text(json.dumps(report, indent=2) + "\n")
    return report


def stage(root, day=None, *, pair=False):
    """Rotate through supported gaps. Cache only a daily attempt marker, never an MP4."""
    day = day or datetime.now(timezone.utc).date()
    pending = {}
    for path in sorted(root.glob("review-wan-*.json")):
        batch = json.loads(path.read_text(encoding="utf-8"))
        if batch.get("version") != 1:
            continue
        for row in batch.get("requests", []):
            if direction(row):
                pending.setdefault((row["story_id"], row["beat"]), row)
    if not pending:
        return "no supported missing shots"
    stamp = root/"ltx-attempt"/day.isoformat()
    stamp.parent.mkdir(exist_ok=True)
    try:
        stamp.touch(exist_ok=False)
    except FileExistsError:
        return "already attempted today"
    keys = sorted(pending)
    start = day.toordinal() % len(keys)
    row = pending[keys[start]]
    out = root/"ltx"
    selections = [(row, out)]
    if pair:
        # Offset by half a rotation so consecutive days cover different shots.
        for i in range(len(keys)):
            other = pending[keys[(start + len(keys)//2 + i) % len(keys)]]
            if direction(other) != direction(row):
                selections.append((other, out/"second"))
                break
    result = []
    for selected, folder in selections:
        try:
            report = generate(selected, folder)
        except (OSError, ValueError, KeyError, IndexError, TypeError, RuntimeError,
                subprocess.SubprocessError) as exc:
            # Never print response text or prompts. A failed first request ends the batch.
            result.append(f"no usable free clip ({type(exc).__name__}), skipped without retry")
            break
        result.append(f"staged {report['filename']} for review only")
    return " / ".join(result)


if __name__ == "__main__":
    print("Free video:", stage(Path(sys.argv[1]), pair=sys.argv[2:] == ["--pair"]))
