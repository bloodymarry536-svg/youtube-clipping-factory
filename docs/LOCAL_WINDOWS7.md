# Temporary local dashboard setup: Windows 7 (32-bit)

This compatibility path is intended only to get the browser dashboard open on the owner's older laptop. It is not a supported or secure public server.

## Requirements

- Windows 7 SP1, 32-bit.
- Python 3.8.10, 32-bit. Python 3.8 is end-of-life and receives no security updates.
- Internet connection for the initial dependency installation.
- Chrome or another browser compatible with the machine.

## Start

1. Install Python 3.8.10 (32-bit). During setup, enable **Add Python to PATH**.
2. Download the repository ZIP from GitHub and extract it to a folder you can find, for example `C:\\YouTubeClippingFactory`.
3. Double-click `START_DASHBOARD_WINDOWS7.bat`.
4. Wait for dependency installation and the server startup message.
5. Open Chrome and visit `http://127.0.0.1:8000`.

Keep the black command window open while using the dashboard. Press Ctrl+C in that window to stop it.

## Local-only safety

The batch file binds the app to `127.0.0.1`, so it listens only on this laptop. It creates a local `.env` with `ALLOW_INSECURE_LOCAL=true` only if no `.env` already exists. This convenience setting is acceptable only for this loopback-only local test. Never expose this configuration to the internet or your home network.

The SQLite queue is stored in `data\\factory.sqlite3`. Keep the whole extracted project folder; do not delete the `data` folder if you want to preserve local queue records.

## Current feature limits

This starts the existing dashboard and its queue foundation. It does not make video clips, download arbitrary YouTube videos, transcribe streams, render Shorts, or upload to YouTube. YouTube URLs are identifiers only. Submit only content for which the required creator and other rights permissions are in place.

The OBS receiver and livestream ingest are not active on this local setup. Do not issue or share OBS stream keys.

## Compatibility note

The project normally uses a newer Python and Pydantic settings stack. The Windows 7 dependency file pins a temporary Python 3.8 / Pydantic 1 environment, and the app configuration includes a fallback for that environment. This is a compatibility experiment on an obsolete OS, not a long-term deployment recommendation. The online deployment must use a supported operating system and current dependencies.
