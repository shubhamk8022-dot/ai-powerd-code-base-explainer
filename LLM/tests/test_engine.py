import stat
from pathlib import PurePosixPath
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import pytest

from LLM.src.chunking import LIMIT, chunks
from LLM.src.ingestion.file_filter import language
from LLM.src.ingestion.repository_scanner import File, scan
from LLM.src.ingestion.zip_extractor import InvalidArchive, extract
from LLM.src.providers import LocalEmbeddings
from LLM.src.vectors import VectorStore


@pytest.mark.parametrize(
    "bad",
    ["../escape.py", "/root.py", "bad\\name.py", "D:/file.js", "link.py", "bomb.py"],
)
def test_reject_and_cleanup(tmp_path, bad):
    source, target = tmp_path / "test.zip", tmp_path / "out"
    with ZipFile(source, "w", ZIP_DEFLATED) as z:
        z.writestr("normal.py", "print(1)")
        if bad == "link.py":
            item = ZipInfo(bad)
            item.external_attr = (stat.S_IFLNK | 0o777) << 16
            z.writestr(item, "somefile")
        else:
            z.writestr(bad, "0" * 1200000 if bad == "bomb.py" else "bad")
    with pytest.raises(InvalidArchive):
        extract(source, target)
    assert not target.exists()


def test_scan_and_filter(tmp_path):
    with ZipFile(tmp_path / "test.zip", "w") as z:
        for path in [
            "node_modules/x.js",
            ".env",
            "secret.json",
            ".git/test.py",
            "dist/test.js",
            "extra/a.py",
            "app.py",
        ]:
            z.writestr(path, "def ok(): return True")
        z.writestr("binary.py", b"\0abc")
        z.writestr("empty.js", "  ")
    extract(tmp_path / "test.zip", tmp_path / "repo", {"extra"})
    files = list(scan(tmp_path / "repo"))
    assert [(f.path, f.language) for f in files] == [("app.py", "Python")]
    assert language(PurePosixPath("a.tsx")) == "TSX"


def test_structure_and_fallback():
    code = "import os\n\nclass Example:\n    def call(self):\n        return 5\n"
    f = File("src/example.py", "Python", len(code), "", code)
    pieces = list(chunks(f))
    assert pieces == list(chunks(f))
    assert (pieces[1].symbol, pieces[1].start, pieces[1].end) == (
        "Example (call)",
        3,
        5,
    )
    f.text = "def unfinished(\n" + "x" * 8200
    pieces = list(chunks(f))
    assert max(len(c.text) for c in pieces) <= LIMIT
    assert "".join(c.text for c in pieces[1:]) == "x" * 8200


def test_vector_isolation_and_cache(tmp_path):
    store = VectorStore(tmp_path / "vectors")
    encoder = LocalEmbeddings()
    data = list(
        chunks(File("a.js", "JavaScript", 1, "", "export function price(){ return 5 }"))
    )
    store.stage("a", "revision_one", None, data, encoder, lambda *_: None)
    assert not store.search("b", "revision_one", "price", encoder)
    assert store.search("a", "revision_one", "price", encoder)[0]["symbol"] == "price"

    def fail(*args):
        raise AssertionError("Unchanged code embedded twice")

    encoder.encode = fail
    store.stage("a", "revision_two", "revision_one", data, encoder, lambda *_: None)
