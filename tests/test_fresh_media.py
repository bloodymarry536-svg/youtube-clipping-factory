import json
import time
from urllib.parse import parse_qs, urlparse

import pytest

from app.niche import fresh_media as fm


def metadata(name="CC BY 4.0",url="https://creativecommons.org/licenses/by/4.0/",restrictions=""):
    return {k:{"value":v} for k,v in {
        "LicenseShortName":name,"LicenseUrl":url,"Artist":"<b>Example Author</b>",
        "Credit":"Own work","Restrictions":restrictions}.items()}


def test_exact_licence_and_creator():
    assert fm.screen_license(metadata())["author"]=="Example Author"
    assert fm.screen_license(metadata("CC0","https://creativecommons.org/publicdomain/zero/1.0/"))["license"]=="CC0-1.0"
    for name,url in [
        ("CC BY-NC 4.0","https://creativecommons.org/licenses/by-nc/4.0/"),
        ("CC BY-SA 4.0","https://creativecommons.org/licenses/by-sa/4.0/"),
        ("CC BY-ND 4.0","https://creativecommons.org/licenses/by-nd/4.0/"),
        ("CC BY 4.0","https://example.org/licenses/by/4.0/"),
        ("CC BY 4.0","https://creativecommons.org/licenses/by-nc/4.0/")]:
        assert fm.screen_license(metadata(name,url)) is None
    assert fm.screen_license(metadata(restrictions="personality rights")) is None


def test_search_breadth_and_no_structured_data_dependency(monkeypatch):
    assert "billboard" in fm.search_queries("Freeway billboard in Vice City")
    def fake(url,host,limit,deadline):
        query=parse_qs(urlparse(url).query)["gsrsearch"][0]
        assert "filetype:video" in query
        assert "haswbstatement" not in query
        return json.dumps({"query":{"pages":{"1":{"title":"File:Billboard.webm","pageid":1,
           "imageinfo":[{"mime":"video/webm","size":1000,"sha1":"a"*40,
           "url":"https://upload.wikimedia.org/example.webm","extmetadata":metadata()}]}}}}).encode()
    monkeypatch.setattr(fm,"get_bytes",fake)
    items=list(fm.candidates("Billboard",time.monotonic()+20))
    assert len(items)==1
    assert items[0]["license"]=="CC-BY-4.0"
    text=fm.attribution_text([{**items[0],"changes":"trimmed and silent"}])
    assert all(v in text for v in ("Example Author","https://commons.wikimedia.org/?curid=1",
                                  "https://creativecommons.org/licenses/by/4.0/","trimmed and silent"))


def test_reject_promotional_wiki_graphics():
    from app.niche.local_visual_director import is_illustrative_title
    assert not is_illustrative_title("File:Wikipedia city campaign logo animation.webm")
    assert not is_illustrative_title("Wikimedia gaming presentation.webm")
    assert is_illustrative_title("Cars driving on a city street.webm")
