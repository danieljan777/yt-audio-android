import stat
import sys
from http.cookiejar import MozillaCookieJar
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app/src/main/python"))
import downloader
import spike

LOGGED = "VISITOR=1; LOGIN_INFO=abc:def; SAPISID=x/y; PREF=f1=2"


@pytest.fixture(autouse=True)
def session(tmp_path, monkeypatch):
    monkeypatch.setattr(spike, "cookies", tmp_path / "cookies.txt")
    monkeypatch.setattr(downloader, "build_options", spike._options)
    spike.use({"node": {}}, None)
    return tmp_path / "cookies.txt"


def test_session_is_saved_for_yt_dlp_and_private(session):
    assert spike.save_session(LOGGED)
    jar = MozillaCookieJar(session)
    jar.load(ignore_discard=True, ignore_expires=True)
    assert {c.name: c.value for c in jar}["PREF"] == "f1=2"
    assert {c.domain for c in jar} == {".youtube.com"} and all(c.secure for c in jar)
    assert stat.S_IMODE(session.stat().st_mode) == 0o600


@pytest.mark.parametrize("header", [None, "", "VISITOR=1; SAPISID=x", "LOGIN_INFO=a"])
def test_not_logged_in_saves_nothing(session, header):
    assert not spike.save_session(header) and not session.exists()


def test_yt_dlp_gets_the_session_only_when_it_exists(session):
    assert "cookiefile" not in downloader.build_options(Path("/m"), Path("/a"))
    spike.save_session(LOGGED)
    assert downloader.build_options(Path("/m"), Path("/a"))["cookiefile"] == str(session)


def test_account_lists_need_login(session, monkeypatch):
    seen = []
    monkeypatch.setattr(downloader, "flat_info", lambda url, limit=1000: seen.append(url) or {"entries": []})
    with pytest.raises(ValueError):
        downloader.list_my_playlists()
    spike.save_session(LOGGED)
    assert downloader.list_my_playlists() == [] and seen


def test_logout_removes_session(session):
    spike.save_session(LOGGED)
    spike.logout()
    assert not session.exists() and not spike.logged_in()
