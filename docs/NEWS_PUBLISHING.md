# Daily news publishing gate

1. Run `niche-daily` (scheduled or manually) to build Shorts. That workflow
   **never uploads** and stores the generated videos plus source manifest as
   the `niche-shorts` artifact.
2. Review the videos in that run's artifact.
3. Run `niche-publish` manually, enter the reviewed build's run ID, and set
   both `upload_enabled=true` and `quality_approved=true`. Both booleans
   default to false. With `upload_enabled=false`, the publish job is skipped.

The adapter accepts only news-lane items that passed the voiceover/caption
transformative-content checks, retains each HTTPS source URL, copies each video
beside the publisher manifest, and hashes each output. Its `original_news`
rights mode is distinct from the gameplay rights gate: it covers original
generated commentary, Kokoro synthetic voice, source citation, and the
pipeline's no-game-footage/no-third-party-music constraint. It does not assert
a licence to Rockstar gameplay or creator footage.

Manual uploads from `niche-publish` are fixed to **unlisted**. The publisher
continues to check OAuth channel identity, clip SHA-256, duplicate/daily quota,
upload status, and YouTube read-back. Public publishing remains separately
gated and is not enabled here.

Required GitHub Actions secrets: `YOUTUBE_OAUTH_CLIENT_ID`,
`YOUTUBE_OAUTH_CLIENT_SECRET`, `YOUTUBE_REFRESH_TOKEN`, and
`YOUTUBE_EXPECTED_CHANNEL_ID`. Never put credentials in repository files.
