import shutil
import stat
import zipfile
from pathlib import Path, PurePosixPath

from .file_filter import language

MAX_UPLOAD = 32 * 1024**2
MAX_EXPANDED = 128 * 1024**2
MAX_FILE = 1024**2
MAX_FILES = 5000


class InvalidArchive(ValueError):
    pass


def validate(archive: zipfile.ZipFile, extra=()):
    members = archive.infolist()
    if not members or len(members) > MAX_FILES:
        raise InvalidArchive("Choose a nonempty ZIP with up to 5,000 entries.")
    seen, selected, total = set(), [], 0
    for item in members:
        raw = item.orig_filename
        path = PurePosixPath(raw)
        kind = stat.S_IFMT(item.external_attr >> 16)
        if (
            not path.parts
            or path.is_absolute()
            or ".." in path.parts
            or "\\" in raw
            or ":" in raw
            or any(ord(c) < 32 for c in raw)
            or len(raw) > 900
            or len(path.parts) > 60
            or any(len(part.encode()) > 240 for part in path.parts)
            or kind not in (0, stat.S_IFREG, stat.S_IFDIR)
            or item.flag_bits & 1
        ):
            raise InvalidArchive(
                "Unsafe path, link, special file or encrypted entry in ZIP."
            )
        total += item.file_size
        if total > MAX_EXPANDED or item.file_size > max(
            1024**2, item.compress_size * 200
        ):
            raise InvalidArchive(
                "ZIP exceeds the expansion or compression ratio limit."
            )
        if item.is_dir() or not language(path, extra) or item.file_size == 0:
            continue
        if item.file_size > MAX_FILE:
            raise InvalidArchive("Source files must be at most 1 MiB each.")
        if str(path).casefold() in seen:
            raise InvalidArchive("Duplicate file paths in ZIP.")
        seen.add(str(path).casefold())
        selected.append((item, path))
    if not selected:
        raise InvalidArchive("No supported source files found in this project.")
    return selected


def extract(source: Path, target: Path, extra=()):
    if source.stat().st_size > MAX_UPLOAD:
        raise InvalidArchive("ZIP exceeds 32 MiB.")
    target.mkdir(parents=True, exist_ok=False)
    try:
        with zipfile.ZipFile(source) as archive:
            selected = validate(archive, extra)
            for item, path in selected:
                dest = target / path
                dest.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(item) as src, dest.open("xb") as out:
                    written = 0
                    while block := src.read(65536):
                        written += len(block)
                        if written > item.file_size:
                            raise InvalidArchive("Invalid file size.")
                        out.write(block)
    except Exception as exc:
        shutil.rmtree(target, ignore_errors=True)
        if isinstance(exc, InvalidArchive):
            raise
        raise InvalidArchive(
            "Could not read this ZIP. Check its format and contents."
        ) from exc
