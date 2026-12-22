"""Z zipa Pythona youtubedl-android wyjmuje biblioteki, których brakuje ffmpeg."""
import io
import os
import sys
import zipfile

NEEDED = ("libandroid-posix-semaphore.so", "libandroid-support.so", "libc++_shared.so",
          "libcrypto.so.3", "libexpat.so.1")

aar, abi, out = sys.argv[1:]
source = zipfile.ZipFile(io.BytesIO(zipfile.ZipFile(aar).read(f"jni/{abi}/libpython.zip.so")))
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as target:
    for name in NEEDED:
        item = source.getinfo(f"usr/lib/{name}")
        while (item.external_attr >> 16) & 0o170000 == 0o120000:  # dowiązanie: weź plik, na który wskazuje
            path = os.path.join(os.path.dirname(item.filename), source.read(item).decode())
            item = source.getinfo(os.path.normpath(path))
        target.writestr(f"usr/lib/{name}", source.read(item))
