from scripts.check_visual_cues import check_cues


def test_hook_must_cover_spoken_phrase_and_payoff_must_overlap():
    words = [
        {"word": "Train!", "start": 2.0, "end": 2.3},
        {"word": "85", "start": 3.0, "end": 3.3},
        {"word": "seconds", "start": 3.3, "end": 3.6},
    ]
    cues = [
        {"role": "hook", "phrase": "train", "start": 0, "end": 1.8},
        {"role": "payoff", "phrase": "85 seconds", "start": 3.2, "end": 4.0},
    ]
    assert [row["status"] for row in check_cues(words, cues, 4)] == [
        "visual_outside_cue", "aligned",
    ]
    cues[0]["end"] = 2.5
    assert [row["status"] for row in check_cues(words, cues, 4)] == ["aligned", "aligned"]
    words.insert(0, {"word": "train", "start": 0.2, "end": 0.4})
    assert check_cues(words, cues, 4)[0]["status"] == "ambiguous_cue"
