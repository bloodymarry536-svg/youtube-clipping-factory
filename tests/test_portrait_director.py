import pytest

from app.niche.portrait_director import (
    portrait_crop, crop_filter, subject_fits, plan_static_portrait,
)


@pytest.mark.parametrize("width,height", [(1920,1080),(3840,2160),(1080,1920),(1081,1921),(720,720)])
def test_crop_geometry(width,height):
    c=portrait_crop(width,height)
    assert c.width*16==c.height*9
    assert c.x>=0 and c.y>=0
    assert c.x+c.width<=width and c.y+c.height<=height
    assert all(v%2==0 for v in (c.width,c.height,c.x,c.y))
    assert "pad" not in crop_filter(c)
    assert "scale=1080:1920" in crop_filter(c)


def test_native_portrait_preserved():
    c=portrait_crop(1080,1920)
    assert (c.width,c.height,c.x,c.y)==(1080,1920,0,0)


def test_offcentre_subject():
    c=plan_static_portrait(1920,1080,[(1400,200,1700,700),(1450,220,1750,710)])
    assert subject_fits(c,(1400,200,1750,710))
    assert c.x>960


def test_fast_motion_requires_tracking_or_replacement():
    with pytest.raises(ValueError,match="tracking or replacement"):
        plan_static_portrait(1920,1080,[(0,200,250,700),(1600,200,1900,700)])


@pytest.mark.parametrize("boxes",[[],[(0,0,2000,100)],[(float("nan"),0,100,100)]])
def test_invalid_evidence_rejected(boxes):
    with pytest.raises(ValueError):
        plan_static_portrait(1920,1080,boxes)
