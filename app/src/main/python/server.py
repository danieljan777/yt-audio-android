"""Serwer w aplikacji: te same adresy co app.py na komputerze, na bibliotece standardowej.

Słucha tylko na 127.0.0.1, ale tam mogą zajrzeć też inne aplikacje w telefonie,
więc każde żądanie musi mieć ciasteczko z losowym tokenem, które zna tylko nasz ekran.
"""
import functools
import json
import re
import secrets
import shutil
import threading
import time
from dataclasses import asdict
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import downloader
import music as storage
import phone
from jobs import JobQueue, check as check_url
from library import Library
from stream import Streamer

STATIC = Path(__file__).resolve().parent / "static"
ASSETS = {"app.css": "text/css", "app.js": "text/javascript", "player.js": "text/javascript",
          "radio.js": "text/javascript", "font.ttf": "font/ttf"}
FILES = {"font.ttf": "fonts/BricolageGrotesque.ttf"}
_running = None


class Refused(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status, self.detail = status, detail


def youtube(action, *args):
    """Błąd danych to 422, błąd YouTube to 502; oba z treścią dla strony."""
    try:
        return action(*args)
    except ValueError as exc:
        raise Refused(422, str(exc))
    except Exception as exc:
        raise Refused(502, str(exc))


def byte_range(header: str | None, size: int) -> tuple[int, int] | None:
    match = re.fullmatch(r"bytes=(\d*)-(\d*)", header or "")
    if not match or not (match[1] or match[2]):
        return None
    if not match[1]:  # ostatnie N bajtów
        return max(size - int(match[2]), 0), size - 1
    start = int(match[1])
    end = min(int(match[2]), size - 1) if match[2] else size - 1
    if start > end:
        raise Refused(416, "poza końcem pliku")
    return start, end


class Server:
    def __init__(self, data: Path, music: Path, download=None, streamer=None, radio=downloader.radio,
                 list_playlist=downloader.list_playlist, list_mine=downloader.list_my_playlists,
                 stream_seconds: float = 10):
        data, music = Path(data), Path(music)
        download = download or storage.saving_to(music, data.parent)
        self.queue = JobQueue(download, data / "jobs.db")
        self.library = Library(music)
        self.streamer = streamer or Streamer()
        self.radio, self.list_playlist, self.list_mine = radio, list_playlist, list_mine
        self.stream_seconds = stream_seconds
        self.token = secrets.token_urlsafe(24)
        self.queue.start()
        self.http = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Handler, self))
        self.http.daemon_threads = True
        self.port = self.http.server_address[1]
        threading.Thread(target=self.http.serve_forever, daemon=True).start()

    def close(self) -> None:
        self.http.shutdown()
        self.http.server_close()
        self.queue.close()


class Handler(BaseHTTPRequestHandler):
    def __init__(self, app: Server, *args):
        self.app = app
        super().__init__(*args)

    def log_message(self, *args):  # adresy żądań nie muszą lądować w logu telefonu
        pass

    def do_GET(self):
        self.handle_request(self.get)

    def do_POST(self):
        self.handle_request(self.post)

    def handle_request(self, route):
        try:
            host = (self.headers.get("Host") or "").rsplit(":", 1)[0]
            if host != "127.0.0.1":  # obca strona nie dostanie się przez swoją domenę
                raise Refused(400, "zły adres")
            cookie = SimpleCookie(self.headers.get("Cookie") or "").get("yt_token")
            if not cookie or not secrets.compare_digest(cookie.value.encode(), self.app.token.encode()):
                raise Refused(401, "brak dostępu")
            parts = urlsplit(self.path)
            route(parts.path, {k: v[0] for k, v in parse_qs(parts.query).items()})
        except Refused as exc:
            self.json({"detail": exc.detail}, exc.status)
        except (BrokenPipeError, ConnectionResetError):  # odtwarzacz przerwał pobieranie
            pass

    def reply(self, body: bytes, mime: str, status: int = 200, headers: dict | None = None):
        self.send_response(status)
        for name, value in ({"Content-Type": mime, "Content-Length": str(len(body))} | (headers or {})).items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def json(self, value, status: int = 200):
        self.reply(json.dumps(value).encode(), "application/json", status)

    def get(self, path: str, query: dict):
        name = path[1:]
        kind, _, key = name.partition("/")
        app = self.app
        if path == "/":
            self.page()
        elif name in ASSETS:
            self.reply((STATIC / FILES.get(name, name)).read_bytes(), ASSETS[name])
        elif path == "/library":
            self.json(app.library.albums())
        elif kind == "cover":
            picture = app.library.cover(key)
            if picture is None:
                raise Refused(404, "brak okładki")
            self.reply(picture[0], picture[1], headers={"X-Content-Type-Options": "nosniff"})
        elif kind == "track":
            self.track(key)
        elif kind == "stream":
            self.stream(key)
        elif path == "/radio":
            own = [t["video"] for a in app.library.albums() for t in a["tracks"] if t["video"]]
            self.json(youtube(app.radio, query.get("source"), query.get("seed"), own))
        elif path == "/playlist":
            url = query.get("url", "")
            youtube(check_url, url)
            self.json(youtube(app.list_playlist, url))
        elif path == "/playlists":
            self.json(youtube(app.list_mine))
        elif path == "/events":
            self.events()
        elif kind == "jobs" and (job := app.queue.get(key)):
            self.json(asdict(job))
        else:
            raise Refused(404, "nie ma takiej strony")

    def post(self, path: str, query: dict):
        kind, _, key = path[1:].partition("/")
        if path == "/jobs":
            self.add_jobs()
        elif kind == "prepare" and re.fullmatch(r"[\w-]{11}", key):
            youtube(self.app.streamer.prepare, key)
            self.send_response(204)
            self.end_headers()
        else:
            raise Refused(404, "nie ma takiej strony")

    def page(self):
        link = ('<a href="/wyloguj">Wyloguj</a>' if phone.logged_in()
                else '<a href="/zaloguj">Zaloguj</a>')
        html = (STATIC / "index.html").read_text(encoding="utf-8").replace("</nav>", f"  {link}\n</nav>", 1)
        self.reply(html.encode(), "text/html; charset=utf-8", headers={"Cache-Control": "no-store"})

    def add_jobs(self):
        try:
            new = json.loads(self.rfile.read(min(int(self.headers.get("Content-Length") or 0), 1_000_000)))
            urls = ([new["url"]] if new.get("url") else []) + list(new.get("urls") or [])
            if not urls or not all(isinstance(url, str) for url in urls):
                raise ValueError("podaj url albo urls")
            jobs = self.app.queue.submit_many(urls, album=new.get("album"))
        except (ValueError, TypeError, AttributeError) as exc:
            raise Refused(422, str(exc))
        self.json({"job_id": jobs[0].id, "job_ids": [job.id for job in jobs]}, 202)

    def track(self, track_id: str):
        found = self.app.library.track(track_id)
        if found is None:
            raise Refused(404, "nie ma takiego utworu")
        path, mime = found
        size = path.stat().st_size
        wanted = byte_range(self.headers.get("Range"), size)
        start, end = wanted or (0, size - 1)
        self.send_response(206 if wanted else 200)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(end - start + 1))
        self.send_header("Accept-Ranges", "bytes")
        if wanted:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.end_headers()
        with path.open("rb") as source:
            if not wanted:
                shutil.copyfileobj(source, self.wfile)
                return
            source.seek(start)
            left = end - start + 1
            while left and (chunk := source.read(min(left, 65536))):
                self.wfile.write(chunk)
                left -= len(chunk)

    def stream(self, video_id: str):
        if not re.fullmatch(r"[\w-]{11}", video_id):
            raise Refused(404, "to nie jest film z YouTube")
        data, start, total, mime = youtube(self.app.streamer.chunk, video_id, self.headers.get("Range"))
        if not data:
            raise Refused(416, "poza końcem pliku")
        self.reply(data, mime, 206, {"Content-Range": f"bytes {start}-{start + len(data) - 1}/{total}",
                                     "Accept-Ranges": "bytes", "Cache-Control": "no-store"})

    def events(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        deadline, last = time.monotonic() + self.app.stream_seconds, None
        while True:
            jobs = [asdict(job) for job in self.app.queue.recent()]
            if jobs != last:
                first = "retry: 1000\n" if last is None else ""
                last = jobs
                self.wfile.write(f"{first}data: {json.dumps(jobs)}\n\n".encode())
                self.wfile.flush()
            if time.monotonic() >= deadline:
                return
            time.sleep(0.5)


def start(files_dir: str, music_dir: str, old_dir: str) -> list[str]:
    """[port, token]; przy ponownym otwarciu ekranu ten sam serwer."""
    global _running
    if _running is None:
        downloader.LIBRARY, downloader.ARCHIVE = Path(music_dir), Path(files_dir) / "archive.txt"
        storage.move_songs(Path(old_dir), Path(music_dir))
        _running = Server(Path(files_dir) / "data", Path(music_dir))
    return [str(_running.port), _running.token]
