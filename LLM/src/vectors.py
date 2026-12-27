from dataclasses import asdict
from pathlib import Path

import chromadb
from chromadb.config import Settings
from chromadb.errors import NotFoundError

from .providers import Embeddings


class VectorStore:
    def __init__(self, path: Path):
        self.client = chromadb.PersistentClient(
            path=str(path), settings=Settings(anonymized_telemetry=False)
        )

    def drop(self, name):
        if name:
            try:
                self.client.delete_collection(name)
            except NotFoundError:
                pass

    def stage(self, pid, name, previous, chunks, encoder: Embeddings, report):
        collection = self.client.create_collection(
            name,
            embedding_function=None,
            configuration={"hnsw": {"space": "cosine"}},
            metadata={"project": pid, "model": encoder.model},
        )
        old = (
            self.client.get_collection(previous, embedding_function=None)
            if previous
            else None
        )
        for i in range(0, len(chunks), 32):
            batch = chunks[i : i + 32]
            ids = [c.id for c in batch]
            cached = {}
            if (
                old
                and old.metadata["project"] == pid
                and old.metadata["model"] == encoder.model
            ):
                result = old.get(
                    ids=ids, include=["embeddings"], where={"project": pid}
                )
                cached = dict(zip(result["ids"], result["embeddings"]))
            missing = [c for c in batch if c.id not in cached]
            if missing:
                vectors = encoder.encode(
                    [f"{c.path} {c.symbol}\n{c.text}" for c in missing]
                )
                cached.update(zip([c.id for c in missing], vectors, strict=True))
            metadata = []
            for c in batch:
                info = asdict(c)
                info.pop("text")
                info.update(project=pid, revision=name)
                metadata.append(info)
            collection.add(
                ids=ids,
                documents=[c.text for c in batch],
                embeddings=[list(cached[key]) for key in ids],
                metadatas=metadata,
            )
            report(30 + int(65 * (i + len(batch)) / len(chunks)), "Indexing code")
        if collection.count() != len(chunks):
            raise RuntimeError("Incomplete vector write")

    def search(self, pid, name, question, encoder: Embeddings):
        index = self.client.get_collection(name, embedding_function=None)
        if index.metadata["project"] != pid:
            return []
        result = index.query(
            query_embeddings=encoder.encode([question], query=True),
            where={"project": pid},
            n_results=min(index.count(), 16),
            include=["documents", "metadatas", "distances"],
        )
        selected, seen = [], set()
        for text, meta in zip(result["documents"][0], result["metadatas"][0]):
            if text in seen or meta["project"] != pid:
                continue
            selected.append({**meta, "text": text})
            seen.add(text)
            if len(selected) == 9:
                break
        return selected
