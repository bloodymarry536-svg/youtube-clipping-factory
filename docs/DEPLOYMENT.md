# Deployment notes (zero-budget first)

## Reality check

The code repository is not a running server. A dependable clipping factory needs a process that can stay alive, persistent storage for the queue and output files, and enough CPU for FFmpeg/transcription. Many free web hosts are designed for demos, not long-running media workers.

## Options

### Oracle Cloud Always Free VM (best candidate for a persistent $0 trial)

Oracle's current Always Free allocation includes up to 1,500 OCPU-hours and 9,000 GB-hours per month on Ampere A1, equivalent to **2 OCPUs and 12 GB RAM total**. This is enough to host a small dashboard and a single CPU worker, although transcription may be slow. Oracle warns that capacity may be unavailable in a home region. It may also reclaim an Always Free VM when CPU, network, and (for A1) memory utilization remain below its stated 20% threshold over a 7-day period.

Official references:
- https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm
- https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier.htm

The free-tier signup may require payment-card verification. Oracle states the card is not charged unless you upgrade. Do not upgrade the account or create paid resources for this project. Configure a budget/compartment quota before creating anything beyond Always Free limits.

### Why Render Free is not the queue host

Render free web services spin down after 15 minutes without inbound traffic, can restart at any time, and do not support persistent disks. A SQLite queue or downloaded clips stored on their default filesystem can disappear after a restart/redeploy. Render is therefore not the target for the actual worker/data store.

Official references:
- https://render.com/docs/free
- https://render.com/docs/faq
- https://render.com/docs/disks

### GitHub Actions

GitHub Actions is suitable for automated tests and short on-demand jobs, not as a permanently running queue worker. Private repository compute and artifact allowances depend on the GitHub plan and additional use may be billed. We will keep CI limited to tests.

Official reference:
- https://docs.github.com/en/actions/concepts/billing-and-usage

## Before making a server public

1. Set `APP_USERNAME` and a strong `APP_PASSWORD` in the host's secret/environment settings.
2. Keep `ALLOW_INSECURE_LOCAL` unset or set it to `false`.
3. Use persistent storage for `DATABASE_PATH` and `OUTPUT_DIR`.
4. Restrict inbound network access and use HTTPS.
5. Back up the database and completed clips.

## What is not deployed yet

The current repository is a tested dashboard/queue foundation. It does **not** yet download source media, transcribe full videos, render clips, or upload Shorts. Those require an authorized source-media path, a real worker runtime, and YouTube OAuth configuration. No video is uploaded automatically.
