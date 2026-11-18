import io
import json
from urllib.error import HTTPError

import pytest

from app.d1_upload_ledger import D1LedgerError, D1UploadLedger


class FakeResponse:
    def __init__(self, payload):
        self.payload = json.dumps(payload).encode()

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self):
        return self.payload


def response(rows=None):
    return {"success": True, "result": [{"success": True, "results": rows or []}]}


def test_reservation_uses_one_atomic_insert_and_binds_values():
    captured = {}

    def opener(request, timeout):
        captured["request"] = request
        captured["timeout"] = timeout
        return FakeResponse(response([{"clip_key": "clip-1"}]))

    ledger = D1UploadLedger("account", "database", "secret-token", opener=opener)
    assert ledger.reserve_upload("channel", "clip-1", "2026-11-18", 5, "now") is True

    request = captured["request"]
    payload = json.loads(request.data.decode())
    assert request.get_method() == "POST"
    assert request.get_header("Authorization") == "Bearer secret-token"
    assert "INSERT INTO youtube_upload_ledger" in payload["sql"]
    assert "RETURNING clip_key" in payload["sql"]
    assert len(payload["params"]) == 9
    # Keep SQL numeric comparison numeric; a string parameter can bypass the quota predicate.
    assert payload["params"][8] == 5
    assert isinstance(payload["params"][8], int)
    assert captured["timeout"] == 15.0


def test_duplicate_or_quota_rejected_when_insert_returns_no_rows():
    ledger = D1UploadLedger(
        "account", "database", "token",
        opener=lambda *_args, **_kwargs: FakeResponse(response([])),
    )
    assert ledger.reserve_upload("channel", "clip-1", "2026-11-18", 5, "now") is False


def test_reconciliation_requires_verified_id_and_only_updates_pending():
    statements = []

    def opener(request, timeout):
        payload = json.loads(request.data.decode())
        statements.append(payload)
        return FakeResponse(response([{"clip_key": "clip-1"}]))

    ledger = D1UploadLedger("account", "database", "token", opener=opener)
    with pytest.raises(ValueError, match="verified YouTube video ID"):
        ledger.complete_upload("channel", "clip-1", " ", "now")

    assert ledger.complete_upload("channel", "clip-1", "yt-123", "now") is True
    assert "status='pending'" in statements[0]["sql"]
    assert statements[0]["params"][0] == "yt-123"


def test_api_error_does_not_echo_secret_token():
    def opener(*_args, **_kwargs):
        raise HTTPError("https://example.invalid", 403, "denied", {}, io.BytesIO(b"secret"))

    ledger = D1UploadLedger("account", "database", "never-print-this", opener=opener)
    with pytest.raises(D1LedgerError, match="HTTP 403") as exc:
        ledger.get_upload("channel", "clip-1")
    assert "never-print-this" not in str(exc.value)


def test_bad_api_response_fails_closed():
    ledger = D1UploadLedger(
        "account", "database", "token",
        opener=lambda *_args, **_kwargs: FakeResponse({"success": False, "result": []}),
    )
    with pytest.raises(D1LedgerError):
        ledger.get_upload("channel", "clip-1")
