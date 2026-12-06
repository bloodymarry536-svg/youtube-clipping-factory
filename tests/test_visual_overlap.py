from app.niche.visual_overlap import review_visual_overlap


def test_reordered_deck_flags_and_one_repeated_frame_does_not():
    frames = [[0, f"{i * 20:02x}" * 48] for i in range(12)]

    def row(video, timeline):
        return {"video_id": video, "visibility": "public", "quota_day": "2026-12-05",
                "status": "uncertain", "originality_evidence": {"timeline_key": timeline}}

    result = review_visual_overlap({"entries": [
        row("original", frames), row("reordered", frames[::-1]),
        row("one_repeated_frame", [frames[0]] * 12), row("missing", None),
    ]})
    assert result["missing_fingerprints"] == ["missing"]
    assert [pair["matched_frames"] for pair in result["pairs"]] == [1, 1, 12]
    assert sum(pair["editorial_review"] for pair in result["pairs"]) == 1
    flagged = next(pair for pair in result["pairs"] if pair["editorial_review"])
    assert flagged["sample_matches"] == [
        {"first": index, "second": 13 - index} for index in range(1, 13)
    ]
