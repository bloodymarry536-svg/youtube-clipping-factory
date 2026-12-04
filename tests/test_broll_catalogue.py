import json
from PIL import Image
from app.niche import broll_catalogue as cat


def test_catalogue_never_promotes_filename_to_review(tmp_path,monkeypatch):
    src=tmp_path/"broll"
    src.mkdir()
    for name in ("car_a.mp4","car_copy.mp4"):
        (src/name).write_bytes(b"same video")
    monkeypatch.setattr(cat,"probe_clip",lambda p:{"duration_s":6.0,"width":540,"height":960,"has_audio":False})
    monkeypatch.setattr(cat,"samples",lambda *args:[Image.new("RGB",(40,60),"red")]*3)
    out=tmp_path/"review"
    data=cat.build_catalogue(src,out)
    assert len(data["entries"])==2
    assert data["entries"][0]["filename_concepts"]==["car"]
    assert not data["semantic_review_complete"]
    assert all(r["visual_review"]["status"]=="pending" and not r["visual_review"]["opening_approved"] for r in data["entries"])
    assert data["possible_duplicates"][0]["basis"]=="identical_bytes"
    assert (out/"review-01.jpg").is_file()
    assert len(json.loads((out/"review-template.json").read_text())["reviews"])==2
