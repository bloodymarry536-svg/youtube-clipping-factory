"""Read-only evidence for N11. No upload, queue join, inference or model download."""
import ast
import hashlib
import json
import math
import os
import re
import urllib.request

SPACE = "zerogpu-aoti/wan2-2-fp8da-aoti-faster"
HUB = "https://huggingface.co"
SPACE_HOST = "https://zerogpu-aoti-wan2-2-fp8da-aoti-faster.hf.space"
MODELS = ("Wan-AI/Wan2.2-I2V-A14B-Diffusers",
          "cbensimon/Wan2.2-I2V-A14B-bf16-Diffusers",
          "Kijai/WanVideo_comfy",
          "cbensimon/WanTransformer3DModel-sm120-cu130-raa")
LORA = "Lightx2v/lightx2v_I2V_14B_480p_cfg_step_distill_rank128_bf16.safetensors"
ARGS = ("input_image", "prompt", "steps", "negative_prompt", "duration_seconds",
        "guidance_scale", "guidance_scale_2", "seed", "randomize_seed")
COMPONENTS = ("Image", "Textbox", "Slider", "Textbox", "Slider", "Slider",
              "Slider", "Slider", "Checkbox")
LIMIT = 4 * 1024 * 1024
# Reviewed public source evidence from probe #4. A changed source needs review.
REVIEWED_SPACE_REVISION = "1ff7432a88d7827eb787ef10c15cbc5c85c841a2"
REVIEWED_SOURCE_SHA256 = "c2a68ee5f877ee9d206383a1b5da4a9e7e1c42f08fbd94fe0161c43101f868c1"
INPUT_LABELS = ("Input Image", "Prompt", "Inference Steps", "Negative Prompt",
                "Duration (seconds)", "Guidance Scale - high noise stage",
                "Guidance Scale 2 - low noise stage", "Seed", "Randomize seed")
OUTPUT_LABELS = ("Generated Video", "Seed")


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # Never forward the HF credential, even on a redirect.
        return None


def get(url, *, token=None):
    """Allowlisted GET only; no credentials on Hub public metadata requests."""
    allowed = {HUB + "/api/spaces/" + SPACE,
               *(HUB + "/api/models/" + model for model in MODELS),
               SPACE_HOST + "/gradio_api/info", SPACE_HOST + "/config"}
    source = re.fullmatch(re.escape(HUB + "/spaces/" + SPACE + "/raw/") +
                          r"[0-9a-f]{40}/app\.py", url)
    if url not in allowed and not source:
        raise ValueError("unapproved metadata URL")
    headers = {"Accept": "application/json" if not source else "text/plain"}
    if token and url in (SPACE_HOST + "/gradio_api/info", SPACE_HOST + "/config"):
        headers["X-HF-Authorization"] = "Bearer " + token
    req = urllib.request.Request(url, headers=headers, method="GET")
    with urllib.request.build_opener(NoRedirect()).open(req, timeout=20) as response:
        payload = response.read(LIMIT + 1)
    if len(payload) > LIMIT:
        raise ValueError("metadata response oversized")
    return payload


def revision(value):
    return value if isinstance(value, str) and re.fullmatch(r"[a-f0-9]{40}", value) else None


def model_summary(data, expected):
    if data.get("id") != expected:
        raise ValueError("unexpected model identity")
    card = data.get("cardData") or {}
    license_id = card.get("license") if isinstance(card, dict) else None
    if not isinstance(license_id, str):
        tags = [t.split(":", 1)[1] for t in data.get("tags", [])
                if isinstance(t, str) and t.startswith("license:")]
        license_id = tags[0] if len(tags) == 1 else None
    if not isinstance(license_id, str) or not re.fullmatch(r"[a-zA-Z0-9_.+-]{1,80}", license_id):
        license_id = None
    names = [x.get("rfilename") for x in data.get("siblings", []) if isinstance(x, dict)]
    return {"id": expected, "revision": revision(data.get("sha")),
            "declared_license": license_id,
            "license_file_present": any(isinstance(n, str) and
                                        n.rsplit("/", 1)[-1].lower().startswith(("license", "copying"))
                                        for n in names),
            "exact_lora_listed": LORA in names if expected == MODELS[2] else None,
            "cleared_for_use": False}


def source_summary(raw):
    """Parse public text, never import or execute the remote application."""
    tree = ast.parse(raw)
    funcs = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "generate_video"]
    if len(funcs) != 1:
        raise ValueError("generator missing")
    f = funcs[0]
    decs = [d for d in f.decorator_list if isinstance(d, ast.Call) and
            isinstance(d.func, ast.Attribute) and d.func.attr == "GPU" and
            isinstance(d.func.value, ast.Name) and d.func.value.id == "spaces"]
    if len(decs) != 1 or decs[0].args or len({k.arg for k in decs[0].keywords}) != len(decs[0].keywords):
        raise ValueError("GPU decorator unknown")
    kwargs = {k.arg: k.value for k in decs[0].keywords}
    size = kwargs.get("size", ast.Constant("large"))
    duration = kwargs.get("duration")
    size = size.value if isinstance(size, ast.Constant) and size.value in ("large", "xlarge") else None
    if size is None or not isinstance(duration, ast.Name) or duration.id != "get_duration":
        raise ValueError("GPU request changed")
    args = tuple(a.arg for a in f.args.args)
    if args != ARGS + ("progress",):
        raise ValueError("source argument order changed")
    if not all(model.encode() in raw for model in MODELS) or LORA.encode() not in raw:
        raise ValueError("source dependencies changed")
    return {"sha256": hashlib.sha256(raw).hexdigest(), "gpu_size": size,
            "documented_quota_multiplier": 1 if size == "large" else 2,
            "source_contract_matches": True, "deployed_source_attested": False}


def observed_contract(info):
    """Only safe identifiers, never remote defaults, descriptions or file data."""
    endpoint = info.get("named_endpoints", {}).get("/generate_video", {})
    def safe(v):
        return v if isinstance(v, str) and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,63}", v) else None
    return {"parameter_names": [safe(p.get("parameter_name")) for p in endpoint.get("parameters", [])][:20],
            "input_components": [safe(p.get("component")) for p in endpoint.get("parameters", [])][:20],
            "return_components": [safe(p.get("component")) for p in endpoint.get("returns", [])][:20]}


def schema_summary(info, config):
    named = info.get("named_endpoints", {})
    e = named.get("/generate_video", {})
    params = e.get("parameters", [])
    args = tuple(p.get("parameter_name") for p in params)
    components = tuple(p.get("component") for p in params)
    returns = tuple(p.get("component") for p in e.get("returns", []))
    dependencies = [d for d in config.get("dependencies", []) if
                    d.get("api_name") == "generate_video"]
    if (args != ARGS or components != COMPONENTS or returns != ("Video", "Slider")
            or len(dependencies) != 1 or type(dependencies[0].get("id")) is not int
            or dependencies[0]["id"] < 0 or len(dependencies[0].get("inputs", [])) != 9
            or len(dependencies[0].get("outputs", [])) != 2):
        raise ValueError("live schema or dependency contract mismatch")
    mapping = dependencies[0]
    definitions = {}
    for c in config.get("components", []):
        cid = c.get("id")
        if type(cid) is not int or cid < 0 or cid in definitions:
            raise ValueError("invalid or ambiguous component identity")
        definitions[cid] = c
    for ids, types, labels in ((mapping["inputs"], COMPONENTS, INPUT_LABELS),
                               (mapping["outputs"], ("Video", "Slider"), OUTPUT_LABELS)):
        if not isinstance(ids, list) or any(type(i) is not int or i < 0 for i in ids) or len(set(ids)) != len(ids):
            raise ValueError("invalid or duplicate component wiring")
        for cid, kind, label in zip(ids, types, labels):
            c = definitions.get(cid, {})
            if c.get("type") != kind.lower() or c.get("props", {}).get("label") != label:
                raise ValueError("component role or type mismatch")
    if mapping["outputs"][1] != mapping["inputs"][7]:
        raise ValueError("seed output does not map to seed input")
    return {"endpoint": "/generate_video", "fn_index": dependencies[0]["id"],
            "argument_order_matches": True, "component_contract_matches": True,
            "schema_sha256": hashlib.sha256(json.dumps(e, sort_keys=True).encode()).hexdigest()}


def reviewed_portrait_estimate(multiplier):
    """Static reviewed-source estimate only; no actual quota charge assertion."""
    if type(multiplier) is not int or multiplier not in (1, 2):
        raise ValueError("unknown multiplier")
    pixels_and_frames = 65 * 480 * 832
    estimate = 10 + 60 * (pixels_and_frames / (81 * 832 * 624)) ** 1.5
    return math.ceil(estimate * multiplier)


def bound_portrait_estimate(rev, raw):
    if rev != REVIEWED_SPACE_REVISION or hashlib.sha256(raw).hexdigest() != REVIEWED_SOURCE_SHA256:
        raise ValueError("unreviewed Space source")
    summary = source_summary(raw)
    if summary["gpu_size"] != "large":
        raise ValueError("unreviewed GPU size")
    return reviewed_portrait_estimate(summary["documented_quota_multiplier"])


def collect(token, fetch=get):
    result = {"generation_calls": 0, "reference_uploads": 0, "submit_allowed": False,
              "models": [], "holds": []}
    try:
        data = json.loads(fetch(HUB + "/api/spaces/" + SPACE))
        if data.get("id") != SPACE or not revision(data.get("sha")):
            raise ValueError("Space revision unavailable")
        rev = data["sha"]
        result["space_revision"] = rev
        raw = fetch(HUB + "/spaces/" + SPACE + "/raw/" + rev + "/app.py")
        result["source"] = source_summary(raw)
        result["static_reviewed_480x832_gpu_seconds"] = bound_portrait_estimate(rev, raw)
    except Exception:
        result["holds"].append("space_source_unverified")
    for model in MODELS:
        try:
            result["models"].append(model_summary(json.loads(fetch(HUB + "/api/models/" + model)), model))
        except Exception:
            result["models"].append({"id": model, "revision": None, "cleared_for_use": False})
            result["holds"].append("model_metadata_unverified")
    try:
        if not token:
            raise ValueError("explicit token missing")
        info = json.loads(fetch(SPACE_HOST + "/gradio_api/info", token=token))
        result["observed_contract"] = observed_contract(info)
        config = json.loads(fetch(SPACE_HOST + "/config", token=token))
        result["schema"] = schema_summary(info, config)
    except Exception:
        result["holds"].append("live_schema_unverified")
    # Metadata is informational, not evidence of deployed weight versions or permission.
    result["holds"].extend(["deployed_weight_revisions_unattested", "exact_artifact_rights_uncleared",
                            "terminal_charge_unverified", "separate_live_approval_required"])
    return result


if __name__ == "__main__":
    print(json.dumps(collect(os.environ.get("HF_QUOTA_READ_TOKEN")), sort_keys=True))
