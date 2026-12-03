"""Experimental portrait director: metadata-first, evidence-gated framing.

No network, paid inference, model weights, or production-pipeline integration.
Automated motion is explicitly weak evidence; plans require trustworthy subject
boxes from an operator or a separately validated detector. The module refuses a
blind center crop when its evidence gate fails.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time

ALGORITHM_VERSION = "portrait-director-v2"
OUTPUT_WIDTH, OUTPUT_HEIGHT, OUTPUT_FPS = 1080, 1920, 60
MIN_CONFIDENCE = 0.60
MAX_ANALYSIS_SECONDS = 30


@dataclass(frozen=True)
class Crop:
    width: int
    height: int
    x: int
    y: int


def _finite_pair(pair, name):
    if len(pair) != 2 or any(type(v) not in (int, float) or not math.isfinite(v) for v in pair):
        raise ValueError(f"Invalid {name}")


def portrait_crop(width: int, height: int, focus=(0.5, 0.5), anchor=(0.5, 0.5)) -> Crop:
    """Largest exact 9:16 even-pixel crop with focus placed at normalized anchor."""
    if type(width) is not int or type(height) is not int or width < 18 or height < 32:
        raise ValueError("Source dimensions are invalid or too small")
    _finite_pair(focus, "focus")
    _finite_pair(anchor, "anchor")
    if any(not 0 <= v <= 1 for v in (*focus, *anchor)):
        raise ValueError("Focus and anchor must be normalized")
    scale = min(width // 18, height // 32)
    crop_w, crop_h = 18 * scale, 32 * scale
    # Correctly preserve the subject anchor; dividing this offset by two would
    # systematically bias crops toward the source center.
    raw_x = focus[0] * width - anchor[0] * crop_w
    raw_y = focus[1] * height - anchor[1] * crop_h
    max_x = width - crop_w
    max_y = height - crop_h
    x = max(0, min(max_x - (max_x % 2), round(raw_x / 2) * 2))
    y = max(0, min(max_y - (max_y % 2), round(raw_y / 2) * 2))
    return Crop(crop_w, crop_h, x, y)


def _rotation_filter(rotation):
    rotation = int(rotation) % 360
    return {0: "", 90: "transpose=clock,", 180: "hflip,vflip,", 270: "transpose=cclock,"}.get(rotation)


def crop_filter(crop: Crop, *, rotation=0, sample_aspect_ratio=1.0,
                output_width=OUTPUT_WIDTH, output_height=OUTPUT_HEIGHT, fps=OUTPUT_FPS) -> str:
    """Build no-padding, no-stretch crop filters. FFmpeg auto-rotation must be disabled."""
    if crop.width <= 0 or crop.height <= 0 or crop.width * 16 != crop.height * 9:
        raise ValueError("Crop must be positive 9:16 geometry")
    if any(type(v) is not int or v <= 0 for v in (output_width, output_height, fps)):
        raise ValueError("Invalid output geometry or frame rate")
    if output_width * 16 != output_height * 9 or not 1 <= fps <= 60:
        raise ValueError("Output must be 9:16 and at most 60 FPS")
    if type(sample_aspect_ratio) not in (int, float) or not math.isfinite(sample_aspect_ratio) or sample_aspect_ratio <= 0:
        raise ValueError("Invalid sample aspect ratio")
    rotation_part = _rotation_filter(rotation)
    if rotation_part is None:
        raise ValueError("Rotation must be a multiple of 90 degrees")
    # Normalize non-square pixels before applying crop coordinates in display space.
    sar_scale = "scale=trunc(iw*{:.8f}/2)*2:ih,setsar=1,".format(sample_aspect_ratio)
    return (sar_scale + rotation_part + f"crop={crop.width}:{crop.height}:{crop.x}:{crop.y},"
            f"scale={output_width}:{output_height}:flags=lanczos,setsar=1,fps={fps},format=yuv420p")


def subject_fits(crop: Crop, box) -> bool:
    if not isinstance(box, (list, tuple)) or len(box) != 4:
        return False
    if any(type(v) not in (int, float) or not math.isfinite(v) for v in box):
        return False
    x1, y1, x2, y2 = box
    return (crop.x <= x1 < x2 <= crop.x + crop.width
            and crop.y <= y1 < y2 <= crop.y + crop.height)


def plan_static_portrait(width, height, boxes):
    """Stable crop around all supplied subject boxes; boxes are source-pixel xyxy."""
    boxes = list(boxes)
    if not boxes or any(not isinstance(b, (tuple, list)) or len(b) != 4
                        or any(type(v) not in (int, float) or not math.isfinite(v) for v in b)
                        or not (0 <= b[0] < b[2] <= width and 0 <= b[1] < b[3] <= height)
                        for b in boxes):
        raise ValueError("Missing or invalid subject evidence")
    envelope = (min(b[0] for b in boxes), min(b[1] for b in boxes),
                max(b[2] for b in boxes), max(b[3] for b in boxes))
    focus = ((envelope[0] + envelope[2]) / (2 * width),
             (envelope[1] + envelope[3]) / (2 * height))
    crop = portrait_crop(width, height, focus)
    if not subject_fits(crop, envelope):
        raise ValueError("Static crop cannot retain subject; tracking or replacement required")
    return crop


def probe_video(path, *, ffprobe="ffprobe", timeout=15):
    """Read stream geometry, duration, rotation, SAR, and frame rate without decoding frames."""
    command = [ffprobe, "-v", "error", "-select_streams", "v:0", "-show_streams",
               "-show_format", "-of", "json", str(path)]
    try:
        payload = json.loads(subprocess.run(command, capture_output=True, text=True,
                                            check=True, timeout=timeout).stdout)
        stream = payload["streams"][0]
        width, height = int(stream["width"]), int(stream["height"])
        duration = float(stream.get("duration") or payload["format"]["duration"])
        sar_text = stream.get("sample_aspect_ratio", "1:1")
        a, b = sar_text.split(":", 1)
        sar = float(a) / float(b)
        rotation = 0
        for side in stream.get("side_data_list", []):
            if "rotation" in side:
                rotation = round(float(side["rotation"])) % 360
        if rotation == 0:
            rotation = round(float((stream.get("tags") or {}).get("rotate", 0))) % 360
        if not (width >= 18 and height >= 32 and math.isfinite(duration) and duration > 0
                and math.isfinite(sar) and sar > 0 and rotation in (0, 90, 180, 270)):
            raise ValueError("Invalid video metadata")
    except (OSError, KeyError, IndexError, TypeError, ValueError, ZeroDivisionError,
            subprocess.SubprocessError) as exc:
        raise ValueError("Could not validate video metadata") from exc
    display_width = round(width * sar)
    display_height = height
    if rotation in (90, 270):
        display_width, display_height = display_height, display_width
    return {"width": width, "height": height, "display_width": display_width,
            "display_height": display_height, "duration_s": duration,
            "sample_aspect_ratio": sar, "rotation": rotation,
            "fps": stream.get("avg_frame_rate", "0/1")}


def rank_footage_candidate(metadata, evidence):
    """Rank only verified candidate evidence; reject rights/relevance/confidence failures.

    evidence fields: rights_eligible, relevance, visual_quality, subject_visibility,
    action_completeness, confidence. Each numeric value is 0..1. Native portrait is
    a modest tie-breaker, never a relevance substitute. Effective crop resolution is
    reported separately so upscaled material cannot be called native HD.
    """
    if evidence.get("rights_eligible") is not True:
        return {"eligible": False, "score": None, "reason": "rights_ineligible"}
    fields = ("relevance", "visual_quality", "subject_visibility", "action_completeness", "confidence")
    values = {}
    for key in fields:
        value = evidence.get(key)
        if type(value) not in (int, float) or not math.isfinite(value) or not 0 <= value <= 1:
            return {"eligible": False, "score": None, "reason": "missing_or_invalid_" + key}
        values[key] = float(value)
    if values["relevance"] < 0.5:
        return {"eligible": False, "score": None, "reason": "irrelevant"}
    if values["confidence"] < MIN_CONFIDENCE:
        return {"eligible": False, "score": None, "reason": "low_confidence"}
    w, h = metadata.get("display_width", 0), metadata.get("display_height", 0)
    crop = portrait_crop(w, h)
    effective_pixels = crop.width * crop.height
    native_portrait = h >= w and abs(w / h - 9 / 16) < 0.015
    hd_pixels = 1080 * 1920
    effective_resolution_factor = min(1.0, effective_pixels / hd_pixels)
    score = (0.32 * values["relevance"] + 0.20 * values["visual_quality"]
             + 0.16 * values["subject_visibility"] + 0.20 * values["action_completeness"]
             + 0.12 * values["confidence"] + (0.04 if native_portrait else 0)
             + 0.03 * effective_resolution_factor)
    return {"eligible": True, "score": round(score, 6),
            "effective_crop_pixels": effective_pixels,
            "effective_crop_resolution": f"{crop.width}x{crop.height}",
            "native_portrait": native_portrait, "native_hd": crop.width >= 1080 and crop.height >= 1920}


def sparse_motion_analysis(path, *, sample_fps=3.0, max_frames=120, timeout=10):
    """Optional OpenCV sparse motion scan. Motion boxes are weak saliency, not semantics.

    This reports motion/cuts only and is deliberately never sufficient approval for a
    portrait crop. OpenCV is optional; no model download or paid service is involved.
    """
    if not 2 <= sample_fps <= 4 or type(max_frames) is not int or not 1 <= max_frames <= 120:
        raise ValueError("Sparse analysis budget out of range")
    try:
        import cv2
    except ImportError as exc:
        raise RuntimeError("Optional OpenCV is unavailable") from exc
    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        raise ValueError("Video decode unavailable")
    started = time.monotonic()
    fps = cap.get(cv2.CAP_PROP_FPS)
    frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    duration = frames / fps if fps > 0 else 0
    if not math.isfinite(duration) or duration <= 0:
        cap.release()
        raise ValueError("Invalid decode duration")
    stride = max(1, round(fps / sample_fps))
    indices = list(range(0, frames, stride))[:max_frames]
    result = []
    previous = None
    try:
        for index in indices:
            if time.monotonic() - started > timeout:
                raise TimeoutError("Sparse analysis time budget exceeded")
            cap.set(cv2.CAP_PROP_POS_FRAMES, index)
            ok, frame = cap.read()
            if not ok:
                continue
            gray = cv2.cvtColor(cv2.resize(frame, (320, 180)), cv2.COLOR_BGR2GRAY)
            cut = False
            motion_box = None
            motion_strength = 0.0
            if previous is not None:
                diff = cv2.absdiff(gray, previous)
                motion_strength = float(diff.mean()) / 255.0
                cut = motion_strength > 0.30
                _, mask = cv2.threshold(diff, 24, 255, cv2.THRESH_BINARY)
                x, y, w, h = cv2.boundingRect(cv2.findNonZero(mask)) if cv2.countNonZero(mask) else (0, 0, 0, 0)
                if w and h and not cut:
                    motion_box = [x / 320, y / 180, (x + w) / 320, (y + h) / 180]
            result.append({"time_s": index / fps, "scene_cut": cut,
                           "motion_strength": round(motion_strength, 6),
                           "motion_bbox_normalized": motion_box,
                           "semantic_confidence": 0.0, "evidence": "motion_saliency_only"})
            previous = gray
    finally:
        cap.release()
    return {"algorithm": ALGORITHM_VERSION, "sample_fps": sample_fps,
            "frames_analyzed": len(result), "elapsed_s": time.monotonic() - started,
            "observations": result}


def plan_adaptive_portrait(width, height, observations, *, confidence, scene_cuts=(),
                           context="action", max_points=120, duration_s=None,
                           max_gap_s=1.0):
    """Create a bounded crop path from externally verified subject boxes.

    observations are (time_seconds, x1, y1, x2, y2) in oriented display pixels.
    This planner preserves the supplied motion envelope and resets its path at cuts.
    Automated motion masks are not valid high-confidence subject observations.
    """
    if (type(confidence) not in (float, int) or type(confidence) is bool
            or not math.isfinite(confidence) or not MIN_CONFIDENCE <= confidence <= 1.0):
        raise ValueError("Low-confidence detection; replace footage or provide reviewed subject boxes")
    if context not in {"human", "vehicle", "action", "exploration", "environment"}:
        raise ValueError("Unsupported framing context")
    observations = list(observations)
    if not observations or len(observations) > max_points:
        raise ValueError("No observations or analysis point budget exceeded")
    cuts = sorted(float(x) for x in scene_cuts)
    if any(not math.isfinite(x) or x < 0 for x in cuts):
        raise ValueError("Invalid shot boundary")
    if any(a >= b for a, b in zip(cuts, cuts[1:])):
        raise ValueError("Duplicate or out-of-order shot boundary")
    if duration_s is not None:
        if type(duration_s) not in (float, int) or type(duration_s) is bool or not math.isfinite(duration_s) or duration_s <= 0:
            raise ValueError("Invalid duration")
        duration_s = float(duration_s)
        if any(cut >= duration_s for cut in cuts):
            raise ValueError("Shot boundary outside source interval")
    if type(max_gap_s) not in (float, int) or type(max_gap_s) is bool or not math.isfinite(max_gap_s) or max_gap_s <= 0:
        raise ValueError("Invalid observation gap limit")
    anchor = {"human": (0.5, 0.34), "vehicle": (0.5, 0.5),
              "action": (0.5, 0.5), "exploration": (0.5, 0.42),
              "environment": (0.5, 0.5)}[context]
    points = []
    scene_index = 0
    last_time = -1.0
    previous_crop_by_scene = {}
    for row in observations:
        if len(row) != 5 or any(type(v) not in (int, float) or not math.isfinite(v) for v in row):
            raise ValueError("Invalid subject observation")
        t, x1, y1, x2, y2 = row
        if t < 0 or t <= last_time or not (0 <= x1 < x2 <= width and 0 <= y1 < y2 <= height):
            raise ValueError("Out-of-order or out-of-frame subject observation")
        while scene_index < len(cuts) and t >= cuts[scene_index]:
            scene_index += 1
        if duration_s is not None and t > duration_s:
            raise ValueError("Subject observation outside source interval")
        if last_time >= 0:
            gap = t - last_time
            if gap > float(max_gap_s):
                previous_scene = 0
                for cut in cuts:
                    if last_time < cut <= t:
                        previous_scene = 1
                        break
                if previous_scene == 0:
                    raise ValueError("Observation gap exceeds coverage limit")
        focus = ((x1 + x2) / (2 * width), (y1 + y2) / (2 * height))
        crop = portrait_crop(width, height, focus, anchor)
        if not subject_fits(crop, (x1, y1, x2, y2)):
            raise ValueError("Impossible subject framing; replace footage")
        previous = previous_crop_by_scene.get(scene_index)
        if previous is not None:
            dx = abs(crop.x - previous[0])
            dy = abs(crop.y - previous[1])
            dt = t - last_time
            velocity = math.hypot(dx, dy) / dt if dt > 0 else 0.0
            if context not in {"action"} and velocity < 24.0 and dx + dy <= 16:
                crop = Crop(previous[2], previous[3], previous[0], previous[1])
        previous_crop_by_scene[scene_index] = (crop.x, crop.y, crop.width, crop.height)
        points.append({"time_s": float(t), "crop": asdict(crop), "scene": scene_index,
                       "confidence": float(confidence), "context": context})
        last_time = t
    if duration_s is not None:
        if point_times := [float(p["time_s"]) for p in points]:
            if point_times[0] > 0.001:
                raise ValueError("Observation coverage starts after source interval")
            if duration_s - point_times[-1] > 0.5:
                raise ValueError("Observation coverage ends before source interval")
    return {"algorithm": ALGORITHM_VERSION, "method": "adaptive_reviewed_subject_boxes",
            "confidence": float(confidence), "source_motion_preserved": True,
            "crop_motion_smoothing": "low-velocity jitter suppressed; rapid action preserved",
            "points": points, "scene_cuts": cuts}


def plan_native_portrait(width, height, *, confidence=0.9, box=None, context="exploration"):
    """Approved native-portrait fallback: prefer no crop unless reviewed evidence needs one."""
    if type(confidence) not in (float, int) or type(confidence) is bool:
        raise ValueError("Invalid native portrait confidence")
    if not MIN_CONFIDENCE <= confidence <= 1.0:
        raise ValueError("Low-confidence native portrait evidence")
    if height < width or abs(width / height - 9 / 16) > 0.015:
        raise ValueError("Source is not a suitable native portrait acquisition")
    crop = portrait_crop(width, height)
    if box is not None:
        if not subject_fits(crop, box):
            raise ValueError("Reviewed subject does not fit native portrait crop")
    return {"algorithm": ALGORITHM_VERSION, "method": "native_portrait_approved",
            "confidence": float(confidence), "source_motion_preserved": True,
            "crop_motion_smoothing": "native portrait; no crop motion needed",
            "points": [{"time_s": 0.0, "crop": asdict(crop), "scene": 0,
                        "confidence": float(confidence), "context": context}],
            "scene_cuts": []}


def choose_autonomous_portrait_plan(metadata, *, approved_native=False,
                                    reviewed_observations=None,
                                    confidence=0.9, context="action",
                                    scene_cuts=(), duration_s=None):
    """Choose a verified portrait plan; never promote raw motion saliency to subject evidence."""
    if type(confidence) not in (int, float) or type(confidence) is bool:
        raise ValueError("Invalid portrait evidence confidence")
    if not math.isfinite(confidence) or confidence < MIN_CONFIDENCE:
        raise ValueError("Low-confidence portrait evidence")
    width = int(metadata.get("display_width", metadata.get("width", 0)))
    height = int(metadata.get("display_height", metadata.get("height", 0)))
    observations = list(reviewed_observations or ())
    if approved_native:
        try:
            return plan_native_portrait(width, height, confidence=confidence,
                                        context=context)
        except ValueError:
            pass
    if observations:
        return plan_adaptive_portrait(width, height, observations,
                                      confidence=confidence, context=context,
                                      scene_cuts=scene_cuts,
                                      duration_s=duration_s or metadata.get("duration_s"))
    raise ValueError("Approved native portrait or reviewed subject observations required")


def load_reviewed_portrait_plan(source, sidecar_path, *, metadata=None,
                                ffprobe="ffprobe"):
    """Resolve an exact-bytes reviewed plan without filename or directory trust."""
    source = Path(source)
    sidecar_path = Path(sidecar_path)
    if not sidecar_path.is_file():
        raise ValueError("Reviewed portrait plan sidecar is unavailable")
    try:
        payload = json.loads(sidecar_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError("Could not read reviewed portrait plan") from exc
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    entry = payload.get("assets", {}).get(digest)
    if not isinstance(entry, dict):
        raise ValueError("Footage has no exact-hash portrait approval")
    metadata = metadata or probe_video(source, ffprobe=ffprobe)
    return choose_autonomous_portrait_plan(
        metadata,
        approved_native=entry.get("approved_native") is True,
        reviewed_observations=entry.get("reviewed_observations"),
        confidence=entry.get("confidence", 0.0),
        context=entry.get("context", "action"),
        scene_cuts=entry.get("scene_cuts", ()),
        duration_s=metadata["duration_s"])


def analysis_cache_key(source, *, shot_interval, output_aspect="9:16", config=None):
    digest = hashlib.sha256()
    with Path(source).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    value = {"sha256": digest.hexdigest(), "shot_interval": list(shot_interval),
             "output_aspect": output_aspect, "algorithm": ALGORITHM_VERSION,
             "config": config or {}}
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                                  allow_nan=False).encode()).hexdigest()


def load_or_analyze(cache_path, source, *, shot_interval, analyzer, config=None):
    """Atomically cache analysis by exact bytes, shot range, aspect, version, config."""
    cache_path = Path(cache_path)
    key = analysis_cache_key(source, shot_interval=shot_interval, config=config)
    try:
        cached = json.loads(cache_path.read_text(encoding="utf-8"))
        if cached.get("key") == key and cached.get("schema") == 1:
            return cached["result"], {"hit": True, "key": key}
    except (OSError, ValueError, TypeError, KeyError):
        pass
    result = analyzer(source)
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    temp = None
    try:
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=cache_path.parent,
                                         delete=False) as stream:
            temp = stream.name
            json.dump({"schema": 1, "key": key, "result": result}, stream,
                      sort_keys=True, allow_nan=False)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp, cache_path)
        temp = None
    finally:
        if temp:
            Path(temp).unlink(missing_ok=True)
    return result, {"hit": False, "key": key}


def measure_cache_overhead(cache_path, source, *, shot_interval, analyzer, repeats=2):
    """Measure cold-cache and warm-cache wall time without changing the analysis payload."""
    if type(repeats) is not int or repeats < 1:
        raise ValueError("Invalid cache repeat count")
    cold_times = []
    warm_times = []
    last_result = None
    for index in range(repeats):
        if index == 0:
            cache_path.unlink(missing_ok=True)
        started = time.monotonic()
        result, info = load_or_analyze(cache_path, source,
                                       shot_interval=shot_interval,
                                       analyzer=analyzer)
        elapsed = time.monotonic() - started
        (warm_times if info["hit"] else cold_times).append(elapsed)
        last_result = result
    return {"cold_s": cold_times,
            "warm_s": warm_times,
            "cold_cache_seconds": sum(cold_times) / len(cold_times),
            "warm_cache_seconds": sum(warm_times) / len(warm_times),
            "result": last_result}


def _linear_expression(points, axis, duration, *, start=0.0):
    """Generate bounded, cut-aware piecewise-linear crop expressions."""
    if not points:
        raise ValueError("Crop plan has no points")
    segments = []
    current = []
    previous_scene = points[0].get("scene", 0)
    for point in points:
        scene = point.get("scene", 0)
        if scene != previous_scene:
            if len(current) >= 1:
                segments.append(current)
            current = []
            previous_scene = scene
        current.append(point)
    if current:
        segments.append(current)

    segment_expressions = []
    for segment in segments:
        values = []
        for point in segment:
            time_s = max(0.0, min(duration, float(point["time_s"]) - start))
            values.append((time_s, int(point["crop"][axis])))
        if not values:
            continue
        expr = str(values[-1][1])
        for i in range(len(values) - 2, -1, -1):
            t0, v0 = values[i]
            t1, v1 = values[i + 1]
            if t1 <= t0:
                continue
            linear = f"({v0}+({v1}-{v0})*(t-{t0:.6f})/{t1-t0:.6f})"
            expr = f"if(lt(t\\,{t1:.6f})\\,{linear}\\,{expr})"
        segment_expressions.append((segment[0], segment[-1], expr))

    if not segment_expressions:
        return str(points[-1]["crop"][axis])
    expr = str(segment_expressions[-1][1]["crop"][axis])
    for first, last, segment_expr in reversed(segment_expressions[:-1]):
        segment_start = max(0.0, float(first["time_s"] - start))
        segment_end = max(segment_start, float(last["time_s"] - start))
        expr = (f"if(between(t\\,{segment_start:.6f}\\,{segment_end:.6f})\\,{segment_expr}\\,{expr})")
    first, last, final_expr = segment_expressions[-1]
    expr = final_expr if len(segment_expressions) == 1 else expr
    return expr


def build_portrait_crop_filter(plan, metadata, *, start=0.0, end=None):
    """Build the reusable aspect-preserving experimental portrait filtergraph."""
    confidence = plan.get("confidence")
    if (type(confidence) not in (int, float) or type(confidence) is bool
            or not math.isfinite(confidence) or not MIN_CONFIDENCE <= confidence <= 1.0
            or not plan.get("points")):
        raise ValueError("Unverified crop plan; blind crop fallback is prohibited")
    end = float(metadata["duration_s"] if end is None else end)
    start = float(start)
    if not (math.isfinite(start) and math.isfinite(end) and 0 <= start < end <= metadata["duration_s"]):
        raise ValueError("Invalid source interval")
    points = plan["points"]
    crops = []
    last_time = -1.0
    for point in points:
        if not isinstance(point, dict) or "time_s" not in point or "crop" not in point:
            raise ValueError("Unverified crop plan; blind crop fallback is prohibited")
        time_s = point["time_s"]
        if (type(time_s) not in (int, float) or type(time_s) is bool
                or not math.isfinite(time_s) or time_s < 0 or time_s <= last_time):
            raise ValueError("Invalid crop-plan observation time")
        last_time = float(time_s)
        try:
            crop = Crop(**point["crop"])
        except (TypeError, ValueError) as exc:
            raise ValueError("Invalid crop-plan crop") from exc
        if (type(crop.width) is not int or type(crop.height) is not int
                or type(crop.x) is not int or type(crop.y) is not int
                or crop.width <= 0 or crop.height <= 0 or crop.width * 16 != crop.height * 9
                or crop.x % 2 or crop.y % 2 or crop.x < 0 or crop.y < 0
                or crop.x + crop.width > metadata["display_width"]
                or crop.y + crop.height > metadata["display_height"]):
            raise ValueError("Invalid or out-of-bounds crop")
        crops.append(crop)
    if len({(c.width, c.height) for c in crops}) != 1:
        raise ValueError("Adaptive crop dimensions must remain constant")
    point_times = [float(point["time_s"]) for point in points]
    native_plan = plan.get("method") == "native_portrait_approved"
    if not native_plan and point_times[0] > start + 0.001:
        raise ValueError("Crop plan does not cover the start of the source interval")
    if not native_plan and point_times[-1] < end - 0.5:
        raise ValueError("Crop plan has an observation gap at the end of the source interval")
    base = crop_filter(crops[0], rotation=metadata["rotation"],
                       sample_aspect_ratio=metadata["sample_aspect_ratio"]).split(",scale=", 1)[0]
    xexpr = _linear_expression(points, "x", end - start, start=start)
    yexpr = _linear_expression(points, "y", end - start, start=start)
    return (base.rsplit(",crop=", 1)[0] +
            f",crop={crops[0].width}:{crops[0].height}:'{xexpr}':'{yexpr}',"
            f"scale={OUTPUT_WIDTH}:{OUTPUT_HEIGHT}:flags=lanczos,setsar=1,fps={OUTPUT_FPS},format=yuv420p")


def render_portrait(source, output, plan, *, start=0.0, end=None, metadata=None,
                    ffmpeg="ffmpeg", ffprobe="ffprobe", timeout=120):
    """Experimental one-shot FFmpeg adapter; framing precedes later overlays/captions."""
    source, output = Path(source), Path(output)
    confidence = plan.get("confidence")
    if (type(confidence) not in (int, float) or type(confidence) is bool
            or not math.isfinite(confidence)
            or not MIN_CONFIDENCE <= confidence <= 1.0 or not plan.get("points")):
        raise ValueError("Unverified crop plan; blind crop fallback is prohibited")
    points = plan["points"]
    metadata = metadata or probe_video(source, ffprobe=ffprobe)
    end = float(metadata["duration_s"] if end is None else end)
    start = float(start)
    if not (math.isfinite(start) and math.isfinite(end) and 0 <= start < end <= metadata["duration_s"]):
        raise ValueError("Invalid source interval")
    vf = build_portrait_crop_filter(plan, metadata, start=start, end=end)
    crops = [Crop(**point["crop"]) for point in points]
    if len({(c.width, c.height) for c in crops}) != 1:
        raise ValueError("Adaptive crop dimensions must remain constant")
    if shutil.which(ffmpeg) is None:
        raise RuntimeError("FFmpeg is required")
    output.parent.mkdir(parents=True, exist_ok=True)
    partial = output.with_name(output.stem + ".partial.mp4")
    command = [ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
               "-noautorotate", "-ss", f"{start:.6f}", "-i", str(source), "-t",
               f"{end-start:.6f}", "-vf", vf, "-map", "0:v:0", "-map", "0:a?",
               "-c:v", "libx264", "-preset", "veryfast", "-crf", "19",
               "-pix_fmt", "yuv420p", "-r", str(OUTPUT_FPS), "-c:a", "aac",
               "-movflags", "+faststart", str(partial)]
    started = time.monotonic()
    try:
        subprocess.run(command, check=True, capture_output=True, timeout=timeout)
        checked = probe_video(partial, ffprobe=ffprobe)
        if (checked["width"], checked["height"]) != (OUTPUT_WIDTH, OUTPUT_HEIGHT):
            raise RuntimeError("Rendered video failed 1080x1920 output validation")
        rendered_duration = checked["duration_s"]
        if abs(rendered_duration - (end - start)) > 0.08:
            raise RuntimeError("Rendered video failed source interval duration validation")
        partial.replace(output)
    except (OSError, subprocess.SubprocessError, ValueError, RuntimeError):
        partial.unlink(missing_ok=True)
        raise
    return {"output": str(output), "width": OUTPUT_WIDTH, "height": OUTPUT_HEIGHT,
            "fps": OUTPUT_FPS, "runtime_s": time.monotonic() - started,
            "method": plan["method"], "confidence": plan["confidence"],
            "effective_crop_resolution": f"{crops[0].width}x{crops[0].height}",
            "native_hd_crop": crops[0].width >= 1080 and crops[0].height >= 1920,
            "rejection_reasons": []}
