import hashlib
import pytest
from app.drive_catalogue import shortlist, retrieve

def fixture(data=b"sample", tags=None, status="approved"):
    digest=hashlib.sha256(data).hexdigest()
    provenance="pexels-123"
    item={"id":digest,"sha256Checksum":digest,"size":str(len(data)),
          "ownedByMe":True,"trashed":False,"mimeType":"video/mp4",
          "appProperties":{"gta_next":"1","kind":"media","sha256":digest,"provenance_id":provenance}}
    row={"sha256":digest,"provenance_id":provenance,"status":status,
         "rights_reviewed":True,"visual_reviewed":True,"concepts":tags or ["car","chase"],
         "page":"https://www.pexels.com/video/123/","license":"operator-reviewed","author":"fixture"}
    return item,row

def test_metadata_first_no_unrelated_or_excluded_download():
    good,row=fixture()
    bad,badrow=fixture(b"bad",["boat"])
    excluded,excludedrow=fixture(b"excluded",status="excluded")
    unknown,_=fixture(b"unknown")
    class Drive:
        def inventory(self): return [bad,excluded,unknown,good,good]
        def download_verified(self,item):
            assert item==good
            return b"sample"
    result=retrieve(Drive(),{"schema":1,"entries":[row,badrow,excludedrow]},"car chase")
    assert len(result)==1 and result[0]["fresh"] is False
    assert result[0]["matches"]==["car","chase"]

@pytest.mark.parametrize("field",["rights_reviewed","visual_reviewed"])
def test_requires_explicit_reviews(field):
    item,row=fixture()
    row[field]=False
    assert shortlist([item],{"schema":1,"entries":[row]},"car")==[]

def test_changed_digest_not_approved():
    item,row=fixture()
    row["sha256"]="a"*64
    assert shortlist([item],{"schema":1,"entries":[row]},"car")==[]

def test_duplicate_review_rejected():
    item,row=fixture()
    with pytest.raises(ValueError):
        shortlist([item],{"schema":1,"entries":[row,row]},"car")

def test_rank_and_bound():
    pairs=[fixture(str(i).encode(),["car","chase"] if i==0 else ["car"]) for i in range(5)]
    result=shortlist([i for i,r in pairs],{"schema":1,"entries":[r for i,r in pairs]},"car chase",limit=2)
    assert len(result)==2 and result[0][0]==pairs[0][0]
