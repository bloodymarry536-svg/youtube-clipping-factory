# Unified media index (experimental)

`app.niche.unified_media_index.UnifiedMediaIndex` is an opt-in experimental index. It is not connected to the Short V1 production pipeline. The JSON store is schema-versioned and atomically replaced; a corrupt or unsupported store is treated as an empty cache. SHA-256 is authoritative content identity. Local size and `mtime_ns` are recorded as hints only, and local contents are hashed on refresh.

Local media is probed on first-seen content. Sampled-frame signatures and pairwise near-duplicate screening are deferred to the metadata shortlist (maximum 12) and cached by content hash. Retrieval requires explicit visual review and rights approval on the selected location/provenance. A local approval does not grant rights to an identical Drive copy, and a Drive registry approval is not copied to the local path. Excluded and unreviewed sources fail closed. Action windows are review metadata, not inferred automatically. Existing footage always has `fresh: false`.

Drive inventory and `download_verified` are reused; retrieval performs no more than three Drive downloads. Shortlisting is deterministic and does not backfill irrelevant candidates. Technical quality favors resolution and useful duration; file size does not contribute to ranking. Similarity is a warning signal only and does not merge records (only exact SHA-256 does).

The included tests use synthetic files and mocked media-analysis/Drive adapters. To benchmark a real checkout, run `python -m pytest -q tests/test_unified_media_index.py` and the repository's normal suite/smoke commands; timings depend on fixture and host and should be recorded with the actual run.
