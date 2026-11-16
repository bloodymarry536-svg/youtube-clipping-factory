# Kaggle worker scaffold

Kaggle CLI connection is tested separately by the manually triggered
`.github/workflows/kaggle-connection-test.yml` workflow.

## Planned worker contract

The future worker notebook will:
1. Accept only a staged, rights-cleared input package.
2. Verify a job ID and input manifest.
3. Process one bounded task at a time.
4. Save output files and a manifest before declaring a safe checkpoint.
5. Never publish to YouTube.
6. Return a result manifest for the controller to collect.

## Current status

This folder is a scaffold only. It does not yet submit notebooks, mount Drive,
download arbitrary YouTube URLs, render video, or upload results. The first
connection test only verifies API authentication and does not use GPU quota.
