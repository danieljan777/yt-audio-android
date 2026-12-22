import os
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app/src/main/python"))
import downloader
import phone
import stream
from yt_dlp.extractor.youtube.jsc._builtin.ejs import EJSBaseJCP


def fake_youtube(monkeypatch, session: bool, failing: int = 0):
    calls = []
    monkeypatch.setattr(downloader, "build_options",
                        lambda *a, **k: {"cookiefile": "/c"} if session else {})

    class Fake:
        def __init__(self, options):
            self.client = options.get("extractor_args", {}).get("youtube", {}).get("player_client")
            calls.append(self.client)

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def extract_info(self, url, download):
            if len(calls) <= failing:
                raise OSError("brak formatów")
            return {"url": "u", "ext": "webm"}

    monkeypatch.setattr(stream, "YoutubeDL", Fake)
    return calls


@pytest.mark.parametrize("session, failing, clients", [
    (True, 0, [["tv_downgraded"]]),           # zalogowany: jeden klient, jedno liczenie
    (True, 1, [["tv_downgraded"], None]),     # gdy nie odda dźwięku, zwykła droga
    (False, 0, [None]),                       # bez logowania bez zmian
])
def test_listening_asks_youtube_as_little_as_possible(monkeypatch, session, failing, clients):
    calls = fake_youtube(monkeypatch, session, failing)
    assert stream.resolve("dQw4w9WgXcQ")[0] == "u"
    assert calls == clients


def test_player_script_is_remembered_and_old_copies_removed(tmp_path, monkeypatch):
    monkeypatch.setattr(EJSBaseJCP, "_ENABLE_PREPROCESSED_PLAYER_CACHE", False)
    section = tmp_path / "challenge-solver"
    section.mkdir()
    old, new = section / "old.json", section / "new.json"
    old.write_text("{}")
    new.write_text("{}")
    month_ago = time.time() - 31 * 86400
    os.utime(old, (month_ago, month_ago))
    phone.remember_player(tmp_path)
    assert EJSBaseJCP._ENABLE_PREPROCESSED_PLAYER_CACHE is True
    assert not old.exists() and new.exists()
