"""Local CPU subject screening for free draft clips. No publication decisions."""
import hashlib
import json
import math
import re
import subprocess
import sys
from pathlib import Path

from .free_video_review import SHOTS, SPACE, STYLE, verify

MODEL = "Xenova/clip-vit-base-patch32"
REVISION = "6b7c523703ae26e39be4b03774966f8571c7f523"
WEIGHTS = {
    "onnx/model_quantized.onnx": "0898a3facfdb27f0a041e57649b4989cfd094e4a0040d6ae75ed69917dfc7328",
    "tokenizer.json": "f7f3b7af117d467b58374797691a6438d3e6b9e9cef800dfd5dced7f697a90cd",
}
FPS = 3
# Use short, visible objects instead of the whole script. The two angles of a
# recurring subject can share a label. Distractors keep blank scenes in play.
SUBJECTS = {
    "wheel|tire": "a loose car tire with a metal wheel rim",
    "wrench": "a wrench lying on a car engine",
    "backfires?|engine": "inside a car looking out through the windshield at night",
    "three wheels|wheels": "a car with its wheel removed exposing the brake rotor",
    "confiscates?": "a police officer holding a wallet",
    "wallet": "a police officer holding a wallet",
    "cruiser|cop": "a police car with flashing lights",
    "cash|lunch": "cash and a sandwich at a food stand",
    "tow truck": "a tow truck pulling a car",
    "repair credit|damage report": "a close-up of a paper receipt",
    "receipt": "a close-up of a paper receipt",
    "deposits": "a tow truck pulling a car",
    "rolls off": "a bicycle next to an ambulance",
    "spare stretcher": "a wheeled medical stretcher in the street",
    "stretcher": "a wheeled medical stretcher in the street",
    "ambulance|bike|bmx": "a bicycle next to an ambulance",
    "finally parks": "a helicopter landing pad seen from above",
    "collective": "a helicopter landing pad seen from above",
    "switch": "a hand operating helicopter cockpit controls",
    "helicopter|chopper|helipad|skids": "a helicopter flying above a rooftop",
    "ceiling": "a shadow on the ceiling of a room",
    "flashlight|investigator": "a flashlight beam in a dark hallway",
    "fleeing": "a person running down a city alley",
    "fled|flees|alley": "a wet neon alley at night",
}
DISTRACTORS = (
    "a blurry street lamp against the night sky", "a blank wall",
    "an empty street", "a parked car seen from outside", "a person's face",
    "a black screen", "a blurry abstract background", "color bars on a screen",
)
LABELS = tuple(dict.fromkeys(SUBJECTS.values())) + DISTRACTORS


def scores(path, model_dir):
    import numpy as np
    import onnxruntime as ort
    from tokenizers import Tokenizer

    raw = subprocess.check_output([
        "ffmpeg", "-v", "error", "-nostdin", "-xerror", "-protocol_whitelist", "file",
        "-f", "mov", "-i", str(path), "-t", "4.4", "-vf",
        f"fps={FPS},scale=224:224:flags=bicubic,format=rgb24",
        "-frames:v", "14", "-f", "rawvideo", "-"
    ], timeout=20)
    pixels = np.frombuffer(raw, np.uint8).reshape(-1, 224, 224, 3).astype(np.float32) / 255
    pixels -= np.array([0.48145466, 0.4578275, 0.40821073], np.float32)
    pixels /= np.array([0.26862954, 0.26130258, 0.27577711], np.float32)
    tok = Tokenizer.from_file(str(model_dir/"tokenizer.json"))
    tok.enable_padding(pad_id=49407, pad_token="<|endoftext|>")
    texts = tok.encode_batch(["a photo of " + label for label in LABELS])
    inputs = {
        "input_ids": np.array([t.ids for t in texts], dtype=np.int64),
        "attention_mask": np.array([t.attention_mask for t in texts], dtype=np.int64),
        "pixel_values": pixels.transpose(0, 3, 1, 2).copy(),
    }
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 2
    session = ort.InferenceSession(str(model_dir/"model_quantized.onnx"), opts,
                                   providers=["CPUExecutionProvider"])
    images, labels = session.run(["image_embeds", "text_embeds"], inputs)
    images /= np.linalg.norm(images, axis=1, keepdims=True)
    labels /= np.linalg.norm(labels, axis=1, keepdims=True)
    return (images @ labels.T).tolist()


def assess(rows, subject):
    """Require a clear winner on most samples and both ending samples.

    These are conservative ranking heuristics, not probabilities. Even a strong
    subject match does not verify the action, camera perspective or branding.
    """
    target = LABELS.index(subject)
    if not 8 <= len(rows) <= 14:
        raise ValueError("unexpected sample count")
    hits, traces = [], []
    for row in rows:
        if len(row) != len(LABELS) or not all(math.isfinite(x) and -1 <= x <= 1 for x in row):
            raise ValueError("invalid similarity matrix")
        margin = row[target] - max(x for i, x in enumerate(row) if i != target)
        hits.append(row[target] >= 0.24 and margin >= 0.005)
        traces.append([round(row[target], 4), round(margin, 4)])
    if not any(hits):
        status = "hold_no_match"
    elif not all(hits[-2:]):
        status = "hold_weak_ending"
    elif sum(hits) * 4 < 3 * len(hits):
        status = "hold_inconsistent"
    else:
        status = "shortlist_for_review"
    return dict(status=status, subject=subject, model=MODEL, revision=REVISION,
                samples_per_second=FPS, samples=len(rows), matches=sum(hits),
                last_two_match=all(hits[-2:]), cosine_and_margin=traces)


def prepare(directory):
    """Download fixed public model files only. Check contents before loading."""
    directory.mkdir(parents=True, exist_ok=True)
    for name, expected in WEIGHTS.items():
        path = directory/Path(name).name
        if not path.exists():
            subprocess.run([
                "curl", "--disable", "--fail", "--silent", "--show-error", "--location",
                "--proto", "=https", "--proto-redir", "=https", "--max-time", "100",
                "--max-filesize", "155000000", "--output", str(path),
                f"https://huggingface.co/{MODEL}/resolve/{REVISION}/{name}"
            ], check=True, timeout=105)
        with path.open("rb") as handle:
            if hashlib.file_digest(handle, "sha256").hexdigest() != expected:
                raise ValueError("model integrity check failed")


def screen(folder, model_dir):
    manifest = folder/"review.json"
    report = json.loads(manifest.read_text())
    filename = report["filename"]
    if (report["source"] != SPACE or report["review_required"] is not True
            or any(report[k] is not False for k in ("rights_approved", "publishable", "visual_match_verified"))
            or not re.fullmatch(r"[a-f0-9]{24}-beat-[1-4]\.mp4", filename)
            or filename != f"{report['story_id']}-beat-{report['beat']}.mp4"):
        raise ValueError("unexpected draft manifest")
    subject = next((SUBJECTS[key] for key, shot in SHOTS if report["prompt"] == shot + STYLE), None)
    if not subject:
        raise ValueError("unknown scene")
    clip = folder/filename
    with clip.open("rb") as handle:
        if hashlib.file_digest(handle, "sha256").hexdigest() != report["sha256"]:
            raise ValueError("draft changed")
    seconds = verify(clip)
    rows = scores(clip, model_dir)
    if abs(len(rows) - seconds * FPS) > 0.6:
        raise ValueError("incomplete sample sequence")
    result = assess(rows, subject)
    report["screening"] = result
    temp = folder/"review.tmp"
    temp.write_text(json.dumps(report, indent=2) + "\n")
    temp.replace(manifest)
    return f"{filename} | {result['status']} | {result['matches']}/{len(rows)} subject matches"


def main(root, model_dir):
    prepare(model_dir)
    for folder in (root, root/"second"):
        if (folder/"review.json").is_file():
            try:
                print(screen(folder, model_dir))
            except Exception as exc:
                # The manifest starts on hold. Keep the video intact for human review.
                print(f"Subject review unavailable ({type(exc).__name__}), draft remains on hold.")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
