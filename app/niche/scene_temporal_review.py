"""Isolated sampled-visual evidence gate. Annotations are not AI detections.

This is an offline review helper, not a production selector or rights approval.
A positive result is a shortlist for a separate full-playback review only.
"""
import math
import re

FPS = 4
MIN_SAMPLE_SPAN = 2.5
FIELDS = ("subject", "pov", "action", "anatomy", "branding")
REQUIRED = ("subject", "pov", "action")
VALUES = {"pass", "fail", "unknown", "not_applicable"}


def finite_number(value):
    return type(value) in (int, float) and math.isfinite(value)


def assess_temporal(*, expected_sha256, observed_sha256, duration, samples,
                    anatomy_required, branding_required, technical_pass,
                    subject_screen_status):
    """Evaluate time-ordered observations for the exact sampled clip.

    No interpolation across unknown/failed samples. A time span is evidence
    between sampled instants, not a measured continuous playback interval.
    An explicit action witness and two strong ending samples are required.
    Failure/unknown never produces a positive flag; optional anatomy/branding
    can be N/A only if not required by the shot plan.
    """
    if (not isinstance(expected_sha256, str)
            or not re.fullmatch(r"[a-f0-9]{64}", expected_sha256)
            or expected_sha256 != observed_sha256
            or not finite_number(duration) or not 2.5 <= duration <= 4.4
            or any(type(v) is not bool for v in
                   (anatomy_required, branding_required, technical_pass))
            or not isinstance(samples, list) or not 10 <= len(samples) <= 18):
        raise ValueError("invalid or changed clip evidence")
    if not isinstance(subject_screen_status, str):
        raise ValueError("invalid subject screening state")
    # The ffmpeg sampling grid is 0, .25, .50... with final sample within
    # one sample period plus a native-frame tolerance of the end.
    if not 0 < duration - (len(samples)-1)/FPS <= 1/FPS + 0.05:
        raise ValueError("incomplete sample coverage")
    good = []
    witnessed = []
    faults = []
    for i, row in enumerate(samples):
        if (not isinstance(row, dict) or not finite_number(row.get("t"))
                or not 0 <= row["t"] < duration
                or (i and row["t"] <= samples[i-1]["t"])
                or abs(row["t"] - i/FPS) > 0.02
                or type(row.get("action_witnessed")) is not bool
                or row.get("ending") not in VALUES
                or any(row.get(k) not in VALUES for k in FIELDS)):
            raise ValueError("malformed or out-of-order visual sample")
        if row["action_witnessed"] and row["action"] != "pass":
            raise ValueError("action witness contradicts action observation")
        required = set(REQUIRED)
        if anatomy_required:
            required.add("anatomy")
        if branding_required:
            required.add("branding")
        problems = [key for key in FIELDS
                    if row[key] != "pass"
                    and not (key not in required and row[key] == "not_applicable")]
        if problems:
            faults.append({"t": row["t"], "fields": problems})
        good.append(not problems)
        witnessed.append(row["action_witnessed"])
    # Only the run containing the actual ending qualifies. Do not sum
    # scattered good clips or infer an unsampled ending.
    end_start = len(samples)
    while end_start and good[end_start-1]:
        end_start -= 1
    if duration - samples[-1]["t"] > 1/FPS + 0.05:
        raise ValueError("incomplete final sample coverage")
    span = (samples[-1]["t"] - samples[end_start]["t"] if end_start < len(samples) else 0.0)
    end_pass = all(row["ending"] == "pass" for row in samples[-2:])
    witnessed_in_run = any(witnessed[end_start:])
    holds = []
    if not technical_pass:
        holds.append("hold_technical")
    if subject_screen_status != "shortlist_for_review":
        holds.append("hold_subject_unverified")
    if not end_pass or not all(good[-2:]):
        holds.append("hold_ending")
    if span < MIN_SAMPLE_SPAN:
        holds.append("hold_insufficient_ending_span")
    if not witnessed_in_run:
        holds.append("hold_action_unverified")
    # A known failure earlier remains visible even when a later segment
    # qualifies; this helper cannot authorize trimming or a new artifact.
    if faults:
        holds.append("hold_sample_defects")
    return {"status": "hold" if holds else "shortlist_for_full_playback",
            "holds": holds, "sha256": expected_sha256, "samples": len(samples),
            "ending_sample_span_seconds": span, "action_witnessed_in_span": witnessed_in_run,
            "sample_faults": faults, "full_playback_verified": False,
            "visual_match_verified": False, "rights_approved": False,
            "publishable": False}
