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
