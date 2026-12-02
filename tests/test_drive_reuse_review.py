import hashlib
from scripts.drive_reuse_review import candidates,review


def item(digest="a"*64,provenance="commons-sha1-"+"b"*40,**extra):
    return {"id":digest,"sha256Checksum":digest,"size":"200","ownedByMe":True,
            "trashed":False,"mimeType":"video/mp4",
            "appProperties":{"gta_next":"1","kind":"media","sha256":digest,
                             "provenance_id":provenance,"protected":"1"},**extra}


def test_select_only_scoped_old_real_source_clips():
    good=item()
    assert candidates([good,item("c"*64,"smoke-test"),item("d"*64,ownedByMe=False),
                       item("e"*64,trashed=True),item("f"*64,size="5000001"),good])==[good]


def test_review_never_counts_old_clips_as_fresh(tmp_path,monkeypatch):
    payload=b"sample media"
    digest=hashlib.sha256(payload).hexdigest()
    record=item(digest,size=str(len(payload)))
    class ReadOnly:
        def inventory(self):
            return [record]
        def download_verified(self,item):
            return payload
    monkeypatch.setattr("scripts.drive_reuse_review.build_catalogue",
                        lambda source,output:{"entries":[{}],"possible_duplicates":[],"rejected":[]})
    result=review(ReadOnly(),tmp_path)
    assert result["fresh_count"]==0 and result["reuse_approved"] is False
    assert result["verified"][0]["uploaded_this_run"] is False
    assert result["verified"][0]["eligible_for_render"] is False
