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
    downloader.build_options = lambda *a, **k: _options(*a, **k) | extra


def prepare(native_dir: str, files_dir: str) -> None:
    native, files = Path(native_dir), Path(files_dir)
    libs, done = files / "ffmpeg", files / "ffmpeg" / "gotowe"
    stamp = str((native / "libffmpeg.zip.so").stat().st_size)
    if not done.exists() or done.read_text() != stamp:
        unpack(native / "libffmpeg.zip.so", libs)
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
