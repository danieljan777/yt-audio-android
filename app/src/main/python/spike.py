"""Próba: czy obecny kod pobiera i układa radio na telefonie, i jak szybko."""
import os
import re
import stat
import time
import zipfile
from pathlib import Path

from yt_dlp import YoutubeDL

import downloader
import stream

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


def my_playlists() -> str:
    titles = [p["title"] for p in downloader.list_my_playlists()]
    return f"Twoje playlisty ({len(titles)}):\n" + "\n".join(titles)


def prepare(native_dir: str, files_dir: str) -> None:
    global cookies
    native, files = Path(native_dir), Path(files_dir)
    cookies = files / "cookies.txt"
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


def video_id(url: str) -> str:
    match = re.search(r"(?:v=|youtu\.be/|shorts/|live/)([\w-]{11})", url)
    if not match:
        raise ValueError("wklej link do filmu z YouTube")
    return match[1]


def download(url: str, out_dir: str) -> list[str]:
    """[ścieżka pliku, opis]."""
    begin = time.monotonic()
    options = downloader.build_options(Path(out_dir), Path(out_dir) / "archive.txt")
    del options["download_archive"]  # w próbie ten sam utwór można pobrać drugi raz
    with YoutubeDL(options) as ydl:
        ydl.add_post_processor(downloader.FillTags(), when="pre_process")
        info = ydl.extract_info(f"https://www.youtube.com/watch?v={video_id(url)}", download=True)
    path = info["requested_downloads"][0]["filepath"]
    size = os.path.getsize(path) / 1024 / 1024
    return [path, f"Pobrano w {time.monotonic() - begin:.1f} s: {os.path.basename(path)} ({size:.1f} MB)"]


def radio(url: str) -> list[str]:
    """[adres dźwięku następnego utworu, opis, nagłówki jako "nazwa: wartość"...]."""
    seed = video_id(url)
    begin = time.monotonic()
    entries = [e for e in downloader.radio(None, seed, [])["entries"] if e["id"] != seed]
    listed = time.monotonic() - begin
    if not entries:
        raise ValueError("YouTube nie zaproponował żadnych utworów")
    begin = time.monotonic()
    for index, entry in enumerate(entries):
        try:
            address, headers, _ = stream.resolve(entry["id"])
            break
        except Exception:  # bez logowania YouTube odmawia części filmów
            if index >= 5:
                raise
    found = time.monotonic() - begin
    text = (f"Lista {len(entries)} utworów w {listed:.1f} s, adres dźwięku w {found:.1f} s, "
            f"odrzuconych przez YouTube: {index}.\nGra: {entry['title']}\n\n"
            + "\n".join(e["title"] for e in entries[index + 1:index + 8]))
    return [address, text, *(f"{k}: {v}" for k, v in headers.items())]
