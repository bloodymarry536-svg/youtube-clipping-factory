# Experimental Drive storage

Use a separate Google Cloud project and a dedicated user OAuth client. Leave the YouTube project and credentials untouched. Keep the Workspace API Standard tier; do not attach billing. Enable the Drive API. Request only https://www.googleapis.com/auth/drive.file. Do not use a service account for consumer My Drive storage.

For initial testing use Google's OAuth Playground with your own Web application client and exact authorized redirect URI https://developers.google.com/oauthplayground. External OAuth apps in Testing issue refresh tokens that expire in seven days; Playground default credentials expire within 24 hours. Move the dedicated consent configuration to production when eligible before relying on unattended operation. Tokens remain revocable.

Set DRIVE_CLIENT_ID, DRIVE_CLIENT_SECRET and DRIVE_REFRESH_TOKEN through secure environment secrets (never chat, source code, shell history, command arguments or logs). Use a trusted private environment. Run python scripts/drive_storage_smoke.py. This checks live account quota and tagged project storage, uploads one tiny app-owned file, downloads it and compares bytes. It does not delete anything. A 5 GB decimal cap and 2 GB account reserve apply to this probe, not yet to the production pipeline. Run only one probe at a time.

The probe is not a full media adapter; no production media transfer or scheduled workflow is enabled. Live authorization and integration tests are still required. No changes to YouTube publishing.

References: https://developers.google.com/workspace/drive/api/guides/api-specific-auth
https://developers.google.com/identity/protocols/oauth2
https://developers.google.com/oauthplayground/
https://developers.google.com/workspace/drive/api/guides/quotas

## Verified progress and rotation boundary (2026-12-02)

Live OAuth and byte integrity smoke passed in run 46821039297, attempt 2.
Live MP4 smoke run 46836093145 passed: two original synthetic clips were uploaded,
downloaded and compared byte-for-byte. They are protected smoke assets; no deletions.

The small media adapter supports approved MP4s up to 5 MB.
Rotation preflight reads live tagged inventory and account quota. It uses
quotaBytesUsed (including retained revisions), not just content length.
Missing quota metadata or missing active pin state blocks planning. Only explicitly
replaceable, unprotected, inactive, owned, checksum-matched project media with
delete capability and a provenance reference may be considered; smoke assets are
excluded. The planner selects the oldest eligible pair at 90% usage or when
capacity requires rotation. Both incoming files must already be validated and
unique; temporary staging must fit inside the 5 GB cap and 2 GB account reserve.

This is read-only planning, not permission to delete. The single-writer lock,
replacement staging, durable journal, live recheck and destructive executor
remain pending. No delete API is called. The production pipeline is unchanged.
