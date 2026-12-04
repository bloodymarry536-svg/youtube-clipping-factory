import json
from app.niche.reviewed_broll import reviewed_assets,same_scene_pairs,CATALOGUE
from app.niche.checkpoints import file_digest


def test_review_reuses_only_exact_bytes(tmp_path):
    a,b,c=[tmp_path/name for name in ("a.mp4","b.mp4","c.mp4")]
    a.write_bytes(b"a")
    b.write_bytes(b"b")
    c.write_bytes(b"c")
    entry={"description":"Car on street","concepts":["car"],"group":"similar_scene","opening_approved":True,"excluded":False}
    catalogue=tmp_path/"catalogue.json"
    catalogue.write_text(json.dumps({"schema":1,"entries":{file_digest(a):entry,file_digest(b):entry}}))
    reviewed=reviewed_assets([a,b,c],catalogue)
    assert set(reviewed)=={a,b}
    assert same_scene_pairs(reviewed)==[(a,b)]
    a.write_bytes(b"changed")
    assert set(reviewed_assets([a,b,c],catalogue))=={b}


def test_real_catalogue_has_fourteen_sampled_reviews():
    payload=json.loads(CATALOGUE.read_text())
    assert len(payload["entries"])==14
    assert sum(r["excluded"] for r in payload["entries"].values())==1
    groups=[r["group"] for r in payload["entries"].values()]
    assert len(groups)-len(set(groups))==4
