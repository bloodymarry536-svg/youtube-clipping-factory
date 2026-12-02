import subprocess
import pytest
from app.niche.cta_timing import full_cta_seconds


def test_full_cta_uses_measured_duration(tmp_path,monkeypatch):
    asset=tmp_path/"cta.mp4"
    asset.write_bytes(b"test")
    monkeypatch.setattr(subprocess,"check_output",lambda *a,**k:"3.230")
    assert full_cta_seconds(asset,24)==pytest.approx(194/60)
    with pytest.raises(ValueError,match="exceeds"):
        full_cta_seconds(asset,57)
    monkeypatch.setattr(subprocess,"check_output",lambda *a,**k:"10")
    with pytest.raises(ValueError,match="review"):
        full_cta_seconds(asset,24)
