import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app/src/main/python"))
import downloader


def youtube(monkeypatch, broken: int):
    """Pierwsze `broken` filmów startowych jest niedostępnych, którekolwiek zostaną wylosowane."""
    tried = []
    monkeypatch.setattr(downloader, "build_options", lambda *a, **k: {"cookiefile": "/c"})
    liked = [{"id": c * 11, "url": "u", "title": c} for c in "abc"]

    def fetch(url, limit=1000):
        if "list=LL" in url:
            return {"entries": liked}
        tried.append(url)
        if len(tried) <= broken:
            raise OSError("Video unavailable")
        return {"entries": [{"id": "d" * 11, "url": "u", "title": "podobny"}]}

    return fetch


def test_unavailable_liked_video_does_not_stop_the_radio(monkeypatch):
    fetch = youtube(monkeypatch, 2)
    assert downloader.radio("liked", None, [], fetch)["entries"][0]["title"] == "podobny"


def test_radio_reports_the_error_when_no_start_works(monkeypatch):
    fetch = youtube(monkeypatch, 3)
    with pytest.raises(OSError):
        downloader.radio("liked", None, [], fetch)
