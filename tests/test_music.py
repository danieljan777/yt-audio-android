import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app/src/main/python"))
import music


def fake_download(names, code=0, fail=False):
    def download(urls, library, archive, progress=None, album=None):
        for name in names:
            (library / name).write_bytes(name.encode())
        with archive.open("a") as done:
            done.write("youtube x\n")
        if fail:
            raise OSError("brak sieci")
        return code

    return download


def run(tmp_path, **fake):
    target = tmp_path / "Music" / "yt-audio"
    download = music.saving_to(target, tmp_path / "private", download=fake_download(**fake))
    return target, download(["u"])


def test_only_finished_audio_reaches_the_music_folder(tmp_path):
    target, code = run(tmp_path, names=["A - B.opus", "A - B.png", "A - B.temp.opus", "C.webm.part"])
    assert code == 0 and [p.name for p in target.iterdir()] == ["A - B.opus"]
    assert (target / "A - B.opus").read_bytes() == b"A - B.opus"
    assert (tmp_path / "private" / "archive.txt").read_text() == "youtube x\n"
    assert not list((tmp_path / "private").glob("job-*"))


def test_a_file_with_the_same_name_is_not_overwritten(tmp_path):
    target = tmp_path / "Music" / "yt-audio"
    target.mkdir(parents=True)
    (target / "A.opus").write_bytes(b"old")
    run(tmp_path, names=["A.opus"])
    assert (target / "A.opus").read_bytes() == b"old"
    assert (target / "A (2).opus").read_bytes() == b"A.opus"


@pytest.mark.parametrize("fake", [{"code": 1}, {"fail": True}])
def test_failed_download_leaves_nothing_and_can_be_repeated(tmp_path, fake):
    try:
        run(tmp_path, names=["A.m4a"], **fake)
    except OSError:
        pass
    assert not list((tmp_path / "Music").rglob("*.m4a"))
    assert not (tmp_path / "private" / "archive.txt").exists()


def test_songs_from_the_old_private_folder_move_over(tmp_path):
    old, target = tmp_path / "old", tmp_path / "Music" / "yt-audio"
    old.mkdir()
    (old / "A.opus").write_bytes(b"a")
    music.move_songs(old, target)
    assert (target / "A.opus").read_bytes() == b"a" and not (old / "A.opus").exists()
    music.move_songs(target, target)  # brak uprawnień: stary i nowy folder to ten sam
    assert [p.name for p in target.iterdir()] == ["A.opus"]
