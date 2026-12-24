import json
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import pytest
from label import make_handler, read
from PIL import Image


@pytest.fixture
def page(tmp_path):
    pic = tmp_path / "a.png"
    Image.new("RGB", (2000, 1000), "gray").save(pic)
    out = tmp_path / "labels.csv"
    server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler([{"path": str(pic), "published": "flooded"}] * 2, out))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}", out
    server.shutdown()


def post(url, body, kind="application/json"):
    req = urllib.request.Request(url + "/save", json.dumps(body).encode(), {"Content-Type": kind})
    return urllib.request.urlopen(req).status


def test_answers_are_saved_and_the_last_one_counts(page):
    url, out = page
    post(url, {"n": 0, "key": "5", "rain": True})
    post(url, {"n": 0, "key": "3", "rain": False})
    assert read(out) == {0: {"key": "3", "rain": False}}
    assert len(out.read_text().splitlines()) == 3


def test_page_never_shows_the_published_label(page):
    url, _ = page
    state = urllib.request.urlopen(url + "/state").read()
    assert b"flooded" not in state
    assert urllib.request.urlopen(url + "/pic/1").headers["Content-Type"] == "image/jpeg"


@pytest.mark.parametrize(
    "body,kind",
    [
        ({"n": 9, "key": "1"}, "application/json"),
        ({"n": 0, "key": "x"}, "application/json"),
        ({"n": 0, "key": "1"}, "text/plain"),
    ],
)
def test_bad_answers_are_refused(page, body, kind):
    url, out = page
    with pytest.raises(urllib.error.HTTPError):
        post(url, body, kind)
    assert not out.exists()
