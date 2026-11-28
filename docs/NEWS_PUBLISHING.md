# Daily news publishing gate

Scheduled runs only build review artifacts. Manual `workflow_dispatch` uploads
require both `upload_enabled=true` and `quality_approved=true`; both default
to false.

The adapter accepts only news-lane items that passed the voiceover/caption
transformative-content checks, retains each HTTPS source URL, copies each video
beside the publisher manifest, and hashes each output. Its `original_news`
rights mode is deliberately distinct from the gameplay rights gate: it covers
original generated commentary, Kokoro synthetic voice, source citation, and
the pipeline's no-game-footage/no-third-party-music constraint. It does not
assert a licence to Rockstar gameplay or creator footage.

Manual uploads from this workflow are fixed to **unlisted**. The publisher
continues to check OAuth channel identity, clip SHA-256, duplicate/daily quota,
upload status, and YouTube read-back. Public publishing remains separately
gated and is not enabled here.

Required GitHub Actions secrets: `YOUTUBE_OAUTH_CLIENT_ID`,
`YOUTUBE_OAUTH_CLIENT_SECRET`, `YOUTUBE_REFRESH_TOKEN`, and
`YOUTUBE_EXPECTED_CHANNEL_ID`. Never put credentials in repository files.
