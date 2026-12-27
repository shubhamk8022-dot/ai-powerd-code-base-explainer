from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path

from .file_filter import TOKEN, language
from .zip_extractor import MAX_FILE


@dataclass
class File:
    path: str
    language: str
    size: int
    digest: str
    text: str


def scan(root: Path, extra=()):
    for path in sorted(root.rglob("*")):
        rel = path.relative_to(root)
        lang = language(rel, extra)
        if (
            not lang
            or path.is_symlink()
            or not path.is_file()
            or path.stat().st_size > MAX_FILE
        ):
            continue
        raw = path.read_bytes()
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeError:
            continue
        if not text.strip() or "\x00" in text or TOKEN.search(text):
            continue
        yield File(
            rel.as_posix(),
            lang,
            len(raw),
            sha256(raw).hexdigest(),
            text.replace("\r\n", "\n").replace("\r", "\n"),
        )
