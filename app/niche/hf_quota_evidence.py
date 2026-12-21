"""Read-only Hugging Face quota evidence. No video, billing or account changes.

The caller must provide its own explicit personal HF token. Use the official
HfApi.get_zero_gpu_quota method. An aggregate quota delta is not a job receipt.
Never serialize tokens or raw identity payloads. No credential discovery.
"""
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import math

from .free_video_preflight import Hold, Snapshot, snapshot_period, FREE_ACCOUNT_CAP


def _seconds(value):
    if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
        raise Hold("invalid quota value")
    return value


def read_free_quota(token, *, api_factory=None, clock=None):
    """Return scoped evidence using a read-only, authenticated provider request.

    The clock is sampled before and after both calls so a slow read cannot be
    presented as fresh. Return an explicit unstarted state when resets_at=None.
    """
    if not isinstance(token, str) or not token.strip():
        raise Hold("explicit Hugging Face token required")
    clock = clock or (lambda: datetime.now(timezone.utc))
    observed = clock()
    try:
        if api_factory is None:
            from huggingface_hub import HfApi
            api_factory = HfApi
        api = api_factory(endpoint="https://huggingface.co", token=token)
        who = api.whoami(token=token)
        quota = api.get_zero_gpu_quota(token=token)
    except Exception as exc:
        # HTTP exceptions can contain auth headers or user information.
        raise Hold("Hugging Face quota or identity read unavailable") from None
    finished = clock()
    if (not isinstance(observed, datetime) or not isinstance(finished, datetime)
            or observed.tzinfo is None or finished.tzinfo is None
            or not 0 <= (finished-observed).total_seconds() <= 60):
        raise Hold("quota observation too old")
    if (not isinstance(who, dict) or who.get("type") != "user" or who.get("isPro") is not False
            or not isinstance(who.get("id"),str) or not who["id"].strip()):
        raise Hold("personal free account unverified")
    try:
        base, remaining, over = (_seconds(getattr(quota,k)) for k in ("base","remaining","overquota_used"))
        reset = quota.resets_at
    except AttributeError:
        raise Hold("unsupported quota response") from None
    if base != FREE_ACCOUNT_CAP or remaining > base or over != 0:
        raise Hold("unexpected tier or paid quota")
    account = sha256(("huggingface:"+who["id"]).encode()).hexdigest()
    if reset is None:
        if remaining != base:
            raise Hold("unstarted quota with missing balance")
        return Snapshot(account,"unstarted",int(base),observed,True)
    if not isinstance(reset,datetime) or reset.tzinfo is None:
        raise Hold("invalid reset timestamp")
    reset = reset.astimezone(timezone.utc)
    start = reset-timedelta(days=1)
    if not start <= observed <= finished < reset:
        raise Hold("quota reset crossed during read")
    return Snapshot(account,snapshot_period(start),math.floor(remaining),observed,True,start,reset)
