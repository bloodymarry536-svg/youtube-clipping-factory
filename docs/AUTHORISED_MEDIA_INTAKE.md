# Authorised media intake

## Purpose

The media-intake worker is a CPU-only, private Kaggle notebook. It validates an operator-supplied permission manifest and inspects supported video-file metadata. It does not download from YouTube, transcribe, edit, render, or upload media.

## Prepare a private Kaggle Dataset

Create a **private** Kaggle Dataset containing:
- One `rights_manifest.json` file.
- One or more source media files in MP4, MOV, MKV, WEBM, or M4V format.

Example manifest:

```json
{
  "creator_name": "Creator or channel name",
  "evidence_reference": "Your written permission record reference",
  "permission_download": true,
  "permission_edit": true,
  "permission_reupload": true,
  "permission_monetize": true
}
```

Only set a permission to true if the creator has explicitly granted that scope. Retain the original permission evidence separately. The manifest is an operator declaration, not independent verification.

## Run

Use GitHub Actions → **Kaggle authorised media intake** → Run workflow. Enter the private Kaggle Dataset slug as `owner/dataset-name`.

The workflow attaches that dataset to the existing private CPU notebook, submits it, retrieves `media_intake_result.json`, and stores the report as a GitHub Actions artifact for seven days.

## Safety

- Notebook is private, CPU-only, and internet-disabled.
- No arbitrary YouTube watch URL is downloaded.
- No video file is copied into GitHub.
- No rendering or publishing happens.
- A green workflow means the intake report was generated. Inspect the report status: only `media_validated` means the permission manifest and media metadata checks passed.
- Creator permission does not automatically clear game publisher rights, licensed music, mods, overlays, or third-party footage.
- Do not place passwords, API tokens, or private signed URLs in the manifest.
- Kaggle dataset upload and notebook execution use Kaggle account resources and may be subject to quotas.
