import io
import json
import os
import time
from zipfile import ZipFile

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from BACKEND.app import db
from BACKEND.app.config import ROOT, settings
from BACKEND.app.main import make_app
from LLM.src.providers import Answer, ProviderError


class MockGemini:
    def __init__(self):
        self.calls = []

    def answer(self, prompt):
        data = json.loads(prompt)
        self.calls.append(data)
        if data["question"] == "offline":
            raise ProviderError("Offline")
        if data["question"] == "unknown":
            return Answer(answer="unsupported", sources=[999])
        n = next(
            (e["number"] for e in data["evidence"] if "def shipping_cost" in e["code"]),
            1,
        )
        return Answer(answer="See the shipping calculation.", sources=[n, n, 999])


def archive(files):
    buffer = io.BytesIO()
    with ZipFile(buffer, "w") as z:
        for name, text in files.items():
            z.writestr(name, text)
    return buffer.getvalue()


def test_workflow(tmp_path):
    if os.getenv("TEST_MYSQL") == "1":
        engine = db.engine
    else:
        engine = create_engine(f"sqlite:///{tmp_path}/sql.db")
        event.listen(
            engine, "connect", lambda conn, _: conn.execute("PRAGMA foreign_keys=ON")
        )
        db.Base.metadata.create_all(engine)
    sessions = sessionmaker(engine, expire_on_commit=False)
    cfg = settings.model_copy(
        update={
            "repository_dir": tmp_path / "repos",
            "upload_dir": tmp_path / "uploads",
            "chroma_persist_dir": tmp_path / "chroma",
            "embedding_provider": "local",
        }
    )
    mock = MockGemini()
    api = make_app(cfg, sessions, mock, recover=False)
    root = "/api/v1/projects"
    with TestClient(api) as client:
        assert client.get("/api/v1/health").status_code == 200
        assert client.post(root, json={"name": " "}).status_code == 422
        assert (
            client.post(
                root,
                json={"name": "abc"},
                headers={"Origin": "https://untrusted.invalid"},
            ).status_code
            == 403
        )

        def new():
            return (
                root
                + "/"
                + client.post(root, json={"name": "Test parcel"}).json()["id"]
            )

        one, two = new(), new()

        def wait(path):
            for i in range(300):
                job = client.get(path + "/index-status").json()
                if job["status"] in ("failed", "ready"):
                    return job
                time.sleep(0.04)
            raise AssertionError("Indexing timed out")

        def upload(path, data):
            response = client.post(
                path + "/upload", files={"file": ("sample.zip", data)}
            )
            assert response.status_code == 202
            return wait(path)

        try:
            sample = {
                p.name: p.read_bytes()
                for p in (ROOT / "sample/parcel-tracker").glob("*.py")
            }
            assert upload(one, archive(sample))["status"] == "ready"
            assert upload(two, archive({"other.py": "other=1"}))["status"] == "ready"
            files = client.get(one + "/files").json()
            assert len(files) == 3
            source = "/files/" + files[0]["id"]
            assert client.get(two + source).status_code == 404
            assert (
                client.get(one + source).json()["text"]
                == sample[files[0]["path"]].decode()
            )
            first = client.post(
                one + "/chat", json={"question": "How does shipping_cost work?"}
            ).json()[1]
            assert len(first["citations"]) == 1
            ref = first["citations"][0]
            assert ref["text"] == "\n".join(
                sample[ref["path"]].decode().splitlines()[ref["start"] - 1 : ref["end"]]
            )
            cid = first["conversation_id"]
            follow = {"conversation_id": cid, "question": "What about express?"}
            assert client.post(two + "/chat", json=follow).status_code == 404
            assert client.post(one + "/chat", json=follow).status_code == 200
            assert len(mock.calls[-1]["history"]) == 2
            path = f"/conversations/{cid}/messages"
            assert client.get(two + path).status_code == 404
            assert len(client.get(one + path).json()) == 4
            assert (
                client.post(one + "/chat", json={"question": "offline"}).status_code
                == 503
            )
            assert not client.post(one + "/chat", json={"question": "unknown"}).json()[
                1
            ]["citations"]
            assert client.post(one + "/reindex").status_code == 202
            assert wait(one)["status"] == "ready"
            assert upload(one, b"bad zip")["status"] == "failed"
            assert client.get(one).json()["status"] == "ready"
            assert upload(one, archive({"new.py": "price=72"}))["status"] == "ready"
            assert [item["path"] for item in client.get(one + "/files").json()] == [
                "new.py"
            ]
            assert client.get(one + path).json()[1]["citations"] == first["citations"]
        finally:
            for path in (one, two):
                client.delete(path)
        assert client.get(one).status_code == 404
        assert not list((tmp_path / "uploads").iterdir())
