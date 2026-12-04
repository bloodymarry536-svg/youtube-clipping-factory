from app.niche.creator_hygiene import clean_creator_description, has_promotion

def test_creator_description_keeps_gameplay_and_drops_ad():
    text = "The player escaped a police chase.\nSponsored by Example. Use my code FAST.\nThe car reached the coast.\nhttps://example.com/deal"
    assert clean_creator_description(text) == "The player escaped a police chase. The car reached the coast."

def test_promotion_detection():
    assert has_promotion("This episode is sponsored by Example.")
    assert has_promotion("Get 20% off.")
    assert has_promotion("Use code FAST.") is False  # generic phrase is not always commercial
    assert not has_promotion("The driver escaped the police.")

def test_empty_and_encoded():
    assert clean_creator_description(None) == ""
    assert has_promotion("Use&#32;my code FAST.")
