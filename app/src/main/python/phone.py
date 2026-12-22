"""To, co na telefonie jest inne niż na komputerze: ffmpeg, silnik JavaScript i sesja YouTube."""
import os
import stat
import time
import zipfile
from pathlib import Path

from yt_dlp.extractor.youtube.jsc._builtin.ejs import EJSBaseJCP

import downloader

_options = downloader.build_options
cookies: Path | None = None  # sesja YouTube w prywatnym folderze aplikacji


def unpack(archive: Path, target: Path) -> None:
    """Jak unzip: dowiązania symboliczne zostają dowiązaniami."""
    with zipfile.ZipFile(archive) as z:
        for info in z.infolist():
            if stat.S_ISLNK(info.external_attr >> 16):
                link = target / info.filename
                link.parent.mkdir(parents=True, exist_ok=True)
                link.unlink(missing_ok=True)
                link.symlink_to(z.read(info).decode())
            else:
                z.extract(info, target)


def use(runtimes: dict, ffmpeg_dir: str | None) -> None:
    """Podmienia w downloader silnik JavaScript i ffmpeg na te z telefonu."""
    extra = {"js_runtimes": runtimes, **({"ffmpeg_location": ffmpeg_dir} if ffmpeg_dir else {})}
    def options(*args, **kwargs):
        session = {"cookiefile": str(cookies)} if logged_in() else {}
        return _options(*args, **kwargs) | extra | session

    downloader.build_options = options


def logged_in() -> bool:
    return cookies is not None and cookies.exists()


def save_session(header: str | None) -> bool:
    """Ciasteczka youtube.com z okna logowania w formacie yt-dlp; False, gdy to nie zalogowana sesja."""
    pairs = [pair.strip().split("=", 1) for pair in (header or "").split(";") if "=" in pair]
    names = {name for name, _ in pairs}
    if "LOGIN_INFO" not in names or not names & {"SAPISID", "__Secure-3PAPISID"}:
        return False
    lines = ["# Netscape HTTP Cookie File"]
    lines += [f".youtube.com\tTRUE\t/\tTRUE\t2147483647\t{name}\t{value}" for name, value in pairs]
    cookies.touch(mode=0o600)
    cookies.chmod(0o600)
    cookies.write_text("\n".join(lines) + "\n")
    return True


def logout() -> None:
    cookies.unlink(missing_ok=True)


def remember_player(cache: Path) -> None:
    """Przygotowany skrypt odtwarzacza YouTube zostaje na dysku: następne liczenie trwa kilka razy krócej.

    yt-dlp domyślnie go nie zapisuje i nie usuwa starych kopii, więc robimy to tutaj.
    """
    EJSBaseJCP._ENABLE_PREPROCESSED_PLAYER_CACHE = True
    for file in (cache / "challenge-solver").glob("*"):
        if file.stat().st_mtime < time.time() - 30 * 86400:
            file.unlink()


def prepare(native_dir: str, files_dir: str) -> None:
    global cookies
    native, files = Path(native_dir), Path(files_dir)
    cookies = files / "cookies.txt"
    remember_player(Path.home() / ".cache" / "yt-dlp")
    libs, done = files / "ffmpeg", files / "ffmpeg" / "gotowe"
    archives = [native / "libffmpeg.zip.so", native / "libffmpegdeps.zip.so"]
    stamp = "-".join(str(a.stat().st_size) for a in archives)
    if not done.exists() or done.read_text() != stamp:
        for archive in archives:
            unpack(archive, libs)
        done.write_text(stamp)
    bin_dir = files / "bin"
    bin_dir.mkdir(exist_ok=True)
    for name, file in (("ffmpeg", "libffmpeg.so"), ("ffprobe", "libffprobe.so"), ("qjs", "libqjs.so")):
        link = bin_dir / name
        link.unlink(missing_ok=True)  # po aktualizacji aplikacji zmienia się jej folder
        link.symlink_to(native / file)
    os.environ["LD_LIBRARY_PATH"] = str(libs / "usr" / "lib")
    use({"quickjs": {"path": str(bin_dir / "qjs")}}, str(bin_dir))
