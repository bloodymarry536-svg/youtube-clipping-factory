from app.niche.pexels_media import select_candidate


def example():
    return {"id":123,"duration":10,"url":"https://www.pexels.com/video/car-driving-123/",
            "user":{"name":"Example Creator"},
            "video_files":[
              {"width":1920,"height":1080,"file_type":"video/mp4","link":"https://videos.pexels.com/horizontal.mp4"},
              {"width":1080,"height":1920,"file_type":"video/mp4","link":"https://videos.pexels.com/large.mp4"},
              {"width":540,"height":960,"file_type":"video/mp4","link":"https://videos.pexels.com/small.mp4"}]}


def test_smallest_suitable_portrait_and_source_metadata():
    r=select_candidate(example(),{"car"})
    assert r["url"].endswith("small.mp4")
    assert r["source_id"]=="pexels-123"
    assert r["author"]=="Example Creator"
    assert r["page"]=="https://www.pexels.com/video/car-driving-123/"
    assert r["license"]=="Pexels License"


def test_reject_unrelated_or_untrusted_sources():
    assert select_candidate(example(),{"boat"}) is None
    v=example()
    v["video_files"]=[{"width":540,"height":960,"file_type":"video/mp4","link":"https://evil.example/clip.mp4"}]
    assert select_candidate(v,{"car"}) is None
    v=example()
    v["duration"]=2
    assert select_candidate(v,{"car"}) is None
