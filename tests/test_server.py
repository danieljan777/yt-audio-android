import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app/src/main/python"))
import phone
import server

VIDEO = "dQw4w9WgXcQ"


class FakeStreamer:
    def chunk(self, video_id, header):
        return b"abc", 0, 10, "audio/webm"

    def prepare(self, video_id):
        self.prepared = video_id


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setattr(phone, "cookies", tmp_path / "cookies.txt")
    music = tmp_path / "music"
    music.mkdir()
    (music / "A - B.opus").write_bytes(b"0123456789")
    done = []

    def download(urls, progress=None, album=None):
        done.extend(urls)
        return 0

    def radio(source, seed, own):
        if source == "bad":
            raise ValueError("nie ma takiego radia")
        return {"title": "Radio", "entries": []}

    running = server.Server(tmp_path / "data", music, download=download, streamer=FakeStreamer(), radio=radio,
                            list_mine=lambda: [{"title": "P", "url": "u"}], stream_seconds=0.6)
    running.done = done
    yield running
    running.close()


def call(app, path, data=None, method=None, token=True, **headers):
    if token:
        headers["Cookie"] = f"yt_token={app.token}"
    request = urllib.request.Request(f"http://127.0.0.1:{app.port}{path}", data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            return response.status, response.headers, response.read()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.headers, exc.read()


def test_other_apps_on_the_phone_get_nothing(app):
    for path in ("/", "/library", "/playlists", "/events"):
        assert call(app, path, token=False)[0] == 401
    assert call(app, "/jobs", b"{}", token=False)[0] == 401
    assert call(app, "/library", Host="evil.example")[0] == 400


def test_page_and_assets(app):
    assert b"Twoja p" in call(app, "/")[2]
    for name in ("app.css", "app.js", "player.js", "radio.js", "font.ttf"):
        assert call(app, f"/{name}")[0] == 200
    assert call(app, "/../phone.py")[0] == 404 and call(app, "/phone.py")[0] == 404


def test_page_offers_login_or_logout(app):
    assert b'href="/zaloguj"' in call(app, "/")[2]
    phone.save_session("LOGIN_INFO=a; SAPISID=b")
    page = call(app, "/")[2]
    assert b'href="/wyloguj"' in page and b'href="/zaloguj"' not in page


def test_library_and_seeking_in_a_track(app):
    album = json.loads(call(app, "/library")[2])[0]
    track = f"/track/{album['tracks'][0]['id']}"
    assert call(app, track)[2] == b"0123456789"
    status, headers, body = call(app, track, Range="bytes=2-4")
    assert (status, body, headers["Content-Range"]) == (206, b"234", "bytes 2-4/10")
    assert call(app, track, Range="bytes=-3")[2] == b"789"
    assert call(app, track, Range="bytes=50-")[0] == 416
    assert call(app, "/track/nie")[0] == 404 and call(app, f"/cover/{album['id']}")[0] == 404


def test_download_job_and_progress_stream(app):
    status, _, body = call(app, "/jobs", json.dumps({"url": f"https://youtu.be/{VIDEO}"}).encode())
    job_id = json.loads(body)["job_id"]
    assert status == 202
    events = call(app, "/events")[2].decode()
    assert events.startswith("retry: 1000") and '"status": "done"' in events
    assert json.loads(call(app, f"/jobs/{job_id}")[2])["status"] == "done"
    assert app.done == [f"https://youtu.be/{VIDEO}"]
    assert call(app, "/jobs", json.dumps({"url": "https://evil.example/x"}).encode())[0] == 422
    assert call(app, "/jobs", b"{}")[0] == 422 and call(app, "/jobs", b"nie json")[0] == 422


def test_listening_radio_and_playlists(app):
    status, headers, body = call(app, f"/stream/{VIDEO}")
    assert (status, body, headers["Content-Range"]) == (206, b"abc", "bytes 0-2/10")
    assert call(app, "/stream/zly")[0] == 404
    assert call(app, f"/prepare/{VIDEO}", b"", method="POST")[0] == 204
    assert json.loads(call(app, "/radio?source=mix")[2])["title"] == "Radio"
    status, _, body = call(app, "/radio?source=bad")
    assert status == 422 and json.loads(body)["detail"] == "nie ma takiego radia"
    assert json.loads(call(app, "/playlists")[2])[0]["title"] == "P"
    assert call(app, "/playlist?url=https://evil.example/")[0] == 422
