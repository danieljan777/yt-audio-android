"""Gotowe utwory trafiają do wspólnego folderu muzyki w telefonie.

Android wpuszcza tam tylko pliki dźwiękowe, więc yt-dlp pracuje w prywatnym folderze,
a do "Muzyka/yt-audio" przenosimy dopiero skończony utwór.
"""
import shutil
import tempfile
from pathlib import Path

import downloader
from library import TYPES


def songs(folder: Path) -> list[Path]:
    return [p for p in sorted(folder.glob("*"))
            if p.suffix.lower() in TYPES and ".temp." not in p.name and p.is_file()]


def place(source: Path, folder: Path) -> Path:
    """Przenosi plik, nie nadpisując; zajęta nazwa dostaje numer.

    Po ponownej instalacji aplikacja może nie widzieć starszego pliku o tej samej nazwie,
    dlatego zajętość poznajemy po błędzie przy tworzeniu, a nie po exists().
    """
    folder.mkdir(parents=True, exist_ok=True)
    for number in range(1, 100):
        name = source.name if number == 1 else f"{source.stem} ({number}){source.suffix}"
        try:
            output = (folder / name).open("xb")
        except (FileExistsError, PermissionError) as exc:
            error = exc
            continue
        try:
            with output, source.open("rb") as data:
                shutil.copyfileobj(data, output)
        except BaseException:
            (folder / name).unlink(missing_ok=True)  # połówka utworu nie zostaje
            raise
        source.unlink()
        return folder / name
    raise error


def move_songs(old: Path, target: Path) -> None:
    """Utwory z poprzedniej wersji aplikacji; czego nie da się przenieść, zostaje na miejscu."""
    if not old.is_dir() or old.resolve() == target.resolve():
        return
    for song in songs(old):
        try:
            place(song, target)
        except OSError as exc:
            print(f"nie przeniesiono {song.name}: {exc}")


def saving_to(target: Path, private: Path, download=downloader.download):
    """Funkcja pobierania dla kolejki: prywatny folder roboczy, potem przeniesienie."""
    archive = private / "archive.txt"

    def run(urls, progress=None, album=None) -> int:
        private.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="job-", dir=private) as job:
            work = Path(job)
            done = work / "archive.txt"
            if archive.exists():
                shutil.copy(archive, done)
            code = download(urls, library=work, archive=done, progress=progress, album=album)
            if code:
                return code
            for song in songs(work):
                place(song, target)
            if done.exists():  # dopiero teraz: po błędzie utwór można pobrać jeszcze raz
                shutil.copy(done, archive)
        return 0

    return run
