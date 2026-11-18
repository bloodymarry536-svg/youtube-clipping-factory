"""Cloudflare D1-backed cross-run upload ledger (opt-in; never auto-provisions resources).

Uses the D1 REST query API and a single atomic INSERT..SELECT..RETURNING
statement for reservation. Credentials are passed at construction and never logged.
"""
from __future__ import annotations

import json
from typing import Any, Callable
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class D1LedgerError(RuntimeError):
    """A safe, credential-redacted D1 API or response error."""


class D1UploadLedger:
    def __init__(
        self,
        account_id: str,
        database_id: str,
        api_token: str,
        *,
        opener: Callable[..., Any] | None = None,
        timeout: float = 15.0,
    ) -> None:
        values = (account_id, database_id, api_token)
        if any(not isinstance(value, str) or not value.strip() for value in values):
            raise ValueError("Cloudflare account ID, D1 database ID and API token are required")
        self._account_id = account_id.strip()
        self._database_id = database_id.strip()
        self._api_token = api_token.strip()
        self._opener = opener or urlopen
        self._timeout = timeout

    def _query(self, sql: str, params: list[str] | None = None) -> list[dict[str, Any]]:
        url = (
            "https://api.cloudflare.com/client/v4/accounts/"
            f"{self._account_id}/d1/database/{self._database_id}/query"
        )
        payload = json.dumps({"sql": sql, "params": params or []}).encode("utf-8")
        request = Request(
            url,
            data=payload,
            headers={
                "Authorization": f"Bearer {self._api_token}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        try:
            with self._opener(request, timeout=self._timeout) as response:
                decoded = json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            raise D1LedgerError(f"Cloudflare D1 request failed with HTTP {exc.code}") from None
        except (URLError, TimeoutError, OSError):
            raise D1LedgerError("Cloudflare D1 request failed or timed out") from None
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise D1LedgerError("Cloudflare D1 returned an invalid JSON response") from None

        if not isinstance(decoded, dict) or decoded.get("success") is not True:
            raise D1LedgerError("Cloudflare D1 rejected the query")
        result = decoded.get("result")
        if not isinstance(result, list) or not result:
            raise D1LedgerError("Cloudflare D1 returned no query result")
        first = result[0]
        if not isinstance(first, dict) or first.get("success") is not True:
            raise D1LedgerError("Cloudflare D1 query did not succeed")
        rows = first.get("results", [])
        if not isinstance(rows, list):
            raise D1LedgerError("Cloudflare D1 returned malformed rows")
        return rows

    def reserve_upload(
        self, channel_id: str, clip_key: str, quota_day: str, daily_limit: int, attempted_at: str
    ) -> bool:
        if not all(isinstance(v, str) and v.strip() for v in
                   (channel_id, clip_key, quota_day, attempted_at)):
            raise ValueError("channel_id, clip_key, quota_day and attempted_at are required")
        if not isinstance(daily_limit, int) or isinstance(daily_limit, bool) or daily_limit < 1:
            raise ValueError("daily_limit must be a positive integer")
        rows = self._query(
            """INSERT INTO youtube_upload_ledger(
                   channel_id, clip_key, quota_day, status, attempted_at
               )
               SELECT ?, ?, ?, 'pending', ?
               WHERE 1=1
                 AND NOT EXISTS (
                     SELECT 1 FROM youtube_upload_ledger
                     WHERE channel_id=? AND clip_key=?
                 )
                 AND (
                     SELECT COUNT(*) FROM youtube_upload_ledger
                     WHERE channel_id=? AND quota_day=?
                 ) < ?
               ON CONFLICT(channel_id, clip_key) DO NOTHING
               RETURNING clip_key""",
            [
                channel_id.strip(), clip_key.strip(), quota_day.strip(), attempted_at.strip(),
                channel_id.strip(), clip_key.strip(), channel_id.strip(), quota_day.strip(),
                str(daily_limit),
            ],
        )
        return bool(rows and rows[0].get("clip_key") == clip_key.strip())

    def complete_upload(self, channel_id: str, clip_key: str, verified_video_id: str,
                        completed_at: str) -> bool:
        if not isinstance(verified_video_id, str) or not verified_video_id.strip():
            raise ValueError("A verified YouTube video ID is required")
        rows = self._query(
            """UPDATE youtube_upload_ledger
               SET status='succeeded', video_id=?, completed_at=?
               WHERE channel_id=? AND clip_key=? AND status='pending'
               RETURNING clip_key""",
            [verified_video_id.strip(), completed_at, channel_id, clip_key],
        )
        return bool(rows and rows[0].get("clip_key") == clip_key)

    def get_upload(self, channel_id: str, clip_key: str) -> dict[str, Any] | None:
        rows = self._query(
            """SELECT channel_id,clip_key,quota_day,status,video_id,attempted_at,completed_at
               FROM youtube_upload_ledger WHERE channel_id=? AND clip_key=? LIMIT 1""",
            [channel_id, clip_key],
        )
        return rows[0] if rows else None

    def list_pending(self, channel_id: str, limit: int = 100) -> list[dict[str, Any]]:
        if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 1000:
            raise ValueError("limit must be an integer between 1 and 1000")
        return self._query(
            """SELECT channel_id,clip_key,quota_day,status,video_id,attempted_at,completed_at
               FROM youtube_upload_ledger
               WHERE channel_id=? AND status='pending'
               ORDER BY attempted_at LIMIT ?""",
            [channel_id, str(limit)],
        )
