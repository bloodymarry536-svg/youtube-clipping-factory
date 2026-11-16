# Livestream intake foundation

## What this feature does now

- Accepts a YouTube Live URL, watch URL, or youtu.be URL and extracts its video ID.
- Records the creator, permission evidence reference, chosen feed method, and explicit permission scopes.
- Persists registrations in SQLite and shows them on the dashboard.
- Distinguishes URL identification from an OBS parallel feed request.

## What it does not do yet

A YouTube URL is an identifier, not a live media feed. This feature does not inspect whether a broadcast is currently live, fetch the stream, record it, or create clips.

An OBS parallel-feed registration is currently stored as `awaiting_obs_ingest_service`. No RTMP/RTMPS/WHIP ingest server, stream key, media relay, segment buffer, or live worker is deployed by this change. Do not enter a creator's YouTube stream key or account credentials into this dashboard.

## Planned live-feed architecture

1. Creator keeps their normal YouTube output.
2. With their consent, OBS sends a second output to a dedicated ingest service using a supported protocol such as RTMP(S) or WHIP.
3. The ingest service authenticates a per-session stream credential and writes short rolling media segments to durable storage.
4. A live controller schedules bounded analysis and clipping tasks on available workers.
5. The dashboard presents candidate clips for human review; publishing remains Private/manual.

OBS documents custom streaming servers and WHIP as supported output approaches. WHIP is WebRTC-based and intended for low-latency publishing. See https://obsproject.com/kb/whip-streaming-guide and https://obsproject.com/kb/obs-studio-overview.

## Rights and safety

The creator's written agreement should explicitly cover receiving/capturing the parallel feed, editing, re-uploading, and monetisation. This is not sufficient to clear third-party footage, licensed music, game publisher rights, overlays, or other rights holders. A YouTube URL alone never authorises capture.

## Deployment and cost gate

Do not promise continuous live processing until an ingest server and durable storage are deployed and monitored. The existing Kaggle notebook smoke-test workflow is a bounded batch test, not a 24/7 live ingest service. This feature adds no paid services and does not start any stream or GPU job.
