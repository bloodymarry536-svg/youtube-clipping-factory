"""Compare measured speech with reviewed visual windows on the same local export."""
import json
import re
import subprocess

from .checkpoints import file_digest


def tokens(text):
    return re.findall(r"[a-z0-9]+", text.casefold())


def check_cues(words, cues, duration):
    if sorted(cue["role"] for cue in cues) != ["hook", "payoff"]:
        raise ValueError("Exactly one hook and one payoff are required.")
    stream = []
    previous_start = 0
    for word in words:
        start, end = word["start"], word["end"]
        if not previous_start <= start < end <= duration:
            raise ValueError("Measured word timings must be ordered and inside the export.")
        stream.extend((token, start, end) for token in tokens(word["word"]))
        previous_start = start

    results = []
    for cue in cues:
        start, end = cue["start"], cue["end"]
        phrase = tokens(cue["phrase"])
        if not phrase or not 0 <= start < end <= duration:
            raise ValueError("Cue phrases and visual windows must be valid.")
        matches = []
        for index in range(len(stream) - len(phrase) + 1):
            chunk = stream[index:index + len(phrase)]
            if [token for token, _, _ in chunk] == phrase:
                matches.append((chunk[0][1], chunk[-1][2]))
        result = {"role": cue["role"], "phrase": cue["phrase"], "visual": [start, end]}
        if len(matches) != 1:
            result["status"] = "ambiguous_cue" if matches else "cue_not_found"
        else:
            speech_start, speech_end = matches[0]
            result["speech"] = [speech_start, speech_end]
            if cue["role"] == "hook":
                aligned = start <= speech_start and speech_end <= end
            else:
                # An action can land during the spoken payoff.
                aligned = max(start, speech_start) < min(end, speech_end)
            result["status"] = "aligned" if aligned else "visual_outside_cue"
        results.append(result)
    return results


def review_export(video, review_path):
    """Verify that reviewed cue timings refer to this exact export."""
    review = json.loads(review_path.read_text())
    if file_digest(video) != review["export_sha256"]:
        raise ValueError("Review timings belong to a different export.")
    duration = float(subprocess.check_output([
        "ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
        "stream=duration", "-of", "csv=p=0", str(video),
    ], text=True).strip())
    return check_cues(review["words"], review["cues"], duration)
