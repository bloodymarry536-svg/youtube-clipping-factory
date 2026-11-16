# Secure OBS ingest foundation

This change adds per-session RTMP publish credentials and an optional MediaMTX receiver service.

## What is implemented

- An OBS-mode session can generate a random 256-bit-style URL-safe publish key once.
- Only the SHA-256 hash is stored in SQLite; the raw key is shown once in the credential page.
- MediaMTX delegates publish authentication to the FastAPI internal endpoint.
- Only RTMP `publish` actions for a registered `live/<session-id>` path with the matching key are accepted.
- MediaMTX exposes RTMP ingest and HLS output. HLS segments are a short rolling buffer in the receiver process; this is not durable recording.
- The normal YouTube URL remains identification metadata. It is not downloaded or used as the live feed.

## Start the receiver

On a Linux cloud VM or server that you control, with Docker Compose installed:

1. Copy `.env.example` to `.env`.
2. Set a strong `APP_USERNAME` and `APP_PASSWORD`.
3. Set `PUBLIC_RTMP_URL` to `rtmp://YOUR_PUBLIC_HOST:1935`.
4. Start with `docker compose up -d --build`.
5. Ensure TCP port 8000 is protected by HTTPS/reverse proxy and authentication; expose RTMP 1935 only as needed. Do not expose the MediaMTX control API.
6. In the dashboard, register an OBS parallel-feed session and generate its key. Copy the key to the creator securely; it is displayed only once.

## OBS settings

- Service: Custom
- Server: the configured public RTMP URL, for example `rtmp://your-host:1935`
- Stream key: the one-time key shown by the dashboard
- Keep the creator's normal YouTube output configured separately. Use OBS multi-output support or a separate OBS instance/profile to send a second authorised feed to this receiver.

## Cost and availability warning

This is software, not free hosting. A publicly reachable server with enough network bandwidth and uptime is still required. Do not assume Kaggle notebooks or GitHub Actions can host a continuous RTMP listener. No paid hosting is provisioned by this repository. A home PC can be used only as a temporary test receiver if network/router/firewall conditions permit; it is not a reliable commercial service host.

## Current limitations

- No automatic live AI analysis, clip rendering, or YouTube upload is included.
- No durable archive is written; HLS segments are transient.
- The dashboard does not yet show connected/disconnected state or revoke keys.
- HTTPS reverse proxy, firewall, TLS, backups, monitoring, and production hardening must be completed before accepting client streams.
- OBS output settings and bandwidth need testing with a small private test stream.
- Creator permission must explicitly cover receiving/capturing the feed, editing, re-uploading and monetisation. Other rights (music, third-party footage, overlays, game publisher rights) remain separate.

## MediaMTX

The supplied `mediamtx.yml` config uses HTTP authentication via the app, disables read/playback authentication exceptions, and sets bounded low-latency HLS segment retention. Review current MediaMTX configuration documentation before upgrading the pinned image version.
