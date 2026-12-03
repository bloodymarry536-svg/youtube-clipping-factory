from PIL import Image, ImageDraw
from app.niche.visual_review import signatures, near_duplicate


def test_sampled_duplicate_detector():
    a=Image.new("RGB",(100,100),"black")
    ImageDraw.Draw(a).rectangle((5,5,50,50),fill="white")
    b=Image.new("RGB",(100,100),"black")
    ImageDraw.Draw(b).ellipse((30,30,90,90),fill="white")
    original=signatures([a,b,a])
    assert near_duplicate(original,signatures([a.resize((200,200)),b.resize((200,200)),a]))
    assert not near_duplicate(original,signatures([Image.new("RGB",(100,100),"red")]*3))



def test_catalogue_accepts_only_explicit_zero_cost_vision():
    from app.niche.visual_review import free_vision_models
    good={"id":"vendor/vision:free","architecture":{"input_modalities":["text","image"],"output_modalities":["text"]},
          "pricing":{"prompt":"0","completion":"0","image":"0"},"supported_parameters":["response_format"]}
    assert free_vision_models({"data":[good,{**good,"id":"vendor/paid"},
        {**good,"id":"vendor/costly:free","pricing":{"prompt":"0","completion":"0","image":"0.01"}},
        {**good,"id":"vendor/text:free","architecture":{"input_modalities":["text"],"output_modalities":["text"]}}]})==[("vendor/vision:free",True)]


def test_verdict_parser_distinguishes_malformed_and_rejected():
    import pytest
    from app.niche.visual_review import parse_verdict, ReviewUnavailable
    with pytest.raises(ReviewUnavailable,match="Malformed"):
        parse_verdict("not JSON")
    with pytest.raises(ReviewUnavailable,match="approval"):
        parse_verdict('{"approved":"false"}')
    assert parse_verdict('{"approved":false,"concepts":[],"kind":"reject"}')["approved"] is False
