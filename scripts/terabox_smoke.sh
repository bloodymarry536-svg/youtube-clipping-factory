#!/usr/bin/env bash
# Manual, non-destructive smoke test. Requires an already-authorized TeraBox CLI.
set -euo pipefail
umask 077
command -v terabox >/dev/null || { echo "Install and authorize the official CLI first."; exit 1; }
command -v timeout >/dev/null || { echo "GNU timeout is required."; exit 1; }
work="$(mktemp -d)"
trap 'rm -rf -- "$work"' EXIT
remote="gta-next-storage-test-$(date -u +%Y%m%dT%H%M%S)-$(basename "$work").txt"
printf 'GTA NEXT storage test: %s\n' "$remote" > "$work/input.txt"
run_cli() {
    if ! timeout 90s terabox --no-check-update "$@" > "$work/cli.log" 2>&1; then
        printf 'TeraBox %s failed or timed out. Inspect locally; do not publish credential-bearing logs.\n' "$1" >&2
        return 1
    fi
}
run_cli quota
run_cli upload "$work/input.txt" "$remote"
run_cli download "$remote" "$work/output.txt"
cmp -s "$work/input.txt" "$work/output.txt" || { echo "Downloaded bytes did not match."; exit 1; }
printf 'PASS: quota query, upload, download, byte-for-byte integrity.\n'
printf 'Test file retained in application sandbox: %s\n' "$remote"
