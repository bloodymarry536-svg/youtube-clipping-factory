"""Obtain a YouTube refresh token interactively without writing it to disk."""

import os
import sys


def main() -> int:
    client_id = os.getenv("YOUTUBE_OAUTH_CLIENT_ID", "").strip()
    client_secret = os.getenv("YOUTUBE_OAUTH_CLIENT_SECRET", "").strip()
    if not client_id or not client_secret:
        print(
            "Set YOUTUBE_OAUTH_CLIENT_ID and YOUTUBE_OAUTH_CLIENT_SECRET first.",
            file=sys.stderr,
        )
        return 1

    from google_auth_oauthlib.flow import InstalledAppFlow

    flow = InstalledAppFlow.from_client_config(
        {
            "installed": {
                "client_id": client_id,
                "client_secret": client_secret,
                "auth_uri": "https://accounts.google.com/o/oauth2/auth",
                "token_uri": "https://oauth2.googleapis.com/token",
                "redirect_uris": ["http://localhost"],
            }
        },
        scopes=[
            "https://www.googleapis.com/auth/youtube.upload",
            "https://www.googleapis.com/auth/youtube.readonly",
            "https://www.googleapis.com/auth/yt-analytics.readonly",
        ],
    )
    credentials = flow.run_local_server(
        port=0,
        access_type="offline",
        prompt="consent",
        authorization_prompt_message="Authorize only the intended GTA NEXT channel.",
    )
    if not credentials.refresh_token:
        print("Google did not return an offline refresh token; no token was saved.", file=sys.stderr)
        return 1
    print("Copy this value directly into your secret manager as YOUTUBE_REFRESH_TOKEN:")
    print(credentials.refresh_token)
    print("The token was not written to a file.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
