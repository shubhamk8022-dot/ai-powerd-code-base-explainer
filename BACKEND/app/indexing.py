import logging
import shutil
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
from threading import RLock

from fastapi import HTTPException
from sqlalchemy import delete, select

from LLM.src.chunking import chunks
from LLM.src.ingestion.repository_scanner import scan
from LLM.src.ingestion.zip_extractor import MAX_UPLOAD, InvalidArchive, extract
from LLM.src.providers import ProviderError

from .db import Job, Project, Source, now, uid

log = logging.getLogger("uvicorn.error")
BUSY = ("queued", "indexing")


class Worker:
    def __init__(self, sessions, store, encoder, uploads: Path, repos: Path, extra=()):
        self.sessions, self.store, self.encoder = sessions, store, encoder
        self.uploads, self.repos, self.extra = uploads, repos, extra
        self.locks = defaultdict(RLock)
        self.executor = ThreadPoolExecutor(max_workers=1)
        for path in uploads, repos:
            path.mkdir(parents=True, exist_ok=True)

    def recover(self):
        with self.sessions() as db:
            for job in db.scalars(select(Job).where(Job.status.in_(BUSY))):
                job.status, job.completed_at, job.error = (
                    "failed",
                    now(),
                    "Indexing interrupted. Retry the import.",
                )
                project = db.get(Project, job.project_id)
                project.status = "ready" if project.collection else "failed"
                self.cleanup("idx_" + job.id, self.repos / project.id / job.id)
                (self.uploads / (job.id + ".zip")).unlink(missing_ok=True)
            db.commit()

    def cleanup(self, collection, path=None):
        try:
            self.store.drop(collection)
        except Exception:  # noqa: BLE001 - stale vectors must not invalidate a committed index
            log.warning("Could not remove an unused vector collection")
        if path:
            shutil.rmtree(path, ignore_errors=True)

    def enqueue(self, db, project, upload=None):
        if project.status in BUSY:
            raise HTTPException(409, "Indexing is already in progress.")
        if not upload and not project.collection:
            raise HTTPException(409, "Import a repository first.")
        jid = uid()
        archive = self.uploads / (jid + ".zip") if upload else None
        try:
            if upload:
                if not upload.filename or not upload.filename.lower().endswith(".zip"):
                    raise HTTPException(422, "Select a ZIP file.")
                with archive.open("xb") as out:
                    while data := upload.file.read(65536):
                        if out.tell() + len(data) > MAX_UPLOAD:
                            raise HTTPException(413, "Upload exceeds 32 MiB.")
                        out.write(data)
            job = Job(id=jid, project_id=project.id)
            db.add(job)
            project.status = "queued"
            db.commit()
            self.executor.submit(
                self.run,
                project.id,
                jid,
                archive,
                Path(upload.filename).name[:255] if upload else None,
            )
            return job
        except Exception:
            if archive:
                archive.unlink(missing_ok=True)
            raise

    def run(self, pid, jid, archive, filename):
        name = "idx_" + jid
        target = self.repos / pid / jid

        def report(value, stage):
            with self.sessions() as db:
                job = db.get(Job, jid)
                job.progress, job.stage = value, stage
                db.commit()

        try:
            with self.sessions() as db:
                job, project = db.get(Job, jid), db.get(Project, pid)
                job.status = project.status = "indexing"
                job.started_at, job.stage, job.progress = now(), "Checking files", 5
                old, location = project.collection, project.location
                db.commit()
            if archive:
                extract(archive, target, self.extra)
            else:
                target = self.repos / location
            report(15, "Parsing source")
            records, pieces, languages = [], [], Counter()
            for file in scan(target, self.extra):
                before = len(pieces)
                for chunk in chunks(file):
                    pieces.append(chunk)
                    if len(pieces) > 20000:
                        raise InvalidArchive(
                            "Over 20,000 code chunks. Import a smaller directory."
                        )
                languages[file.language] += 1
                records.append(
                    Source(
                        project_id=pid,
                        path=file.path,
                        path_hash=sha256(file.path.encode()).hexdigest(),
                        language=file.language,
                        size=file.size,
                        digest=file.digest,
                        chunks=len(pieces) - before,
                    )
                )
            if not pieces:
                raise InvalidArchive(
                    "No readable source found. Check file formats and ignored paths."
                )
            self.store.stage(pid, name, old, pieces, self.encoder, report)
            with self.locks[pid], self.sessions() as db:
                project, job = db.get(Project, pid), db.get(Job, jid)
                db.execute(delete(Source).where(Source.project_id == pid))
                db.add_all(records)
                project.collection, project.model = name, self.encoder.model
                project.file_count, project.chunk_count = len(records), len(pieces)
                project.languages, project.indexed_at, project.status = (
                    dict(languages.most_common()),
                    now(),
                    "ready",
                )
                if archive:
                    project.location, project.original_filename = (
                        f"{pid}/{jid}",
                        filename,
                    )
                job.status, job.progress, job.stage, job.completed_at = (
                    "ready",
                    100,
                    "Indexed",
                    now(),
                )
                db.commit()
            self.cleanup(old, self.repos / location if archive and location else None)
        except Exception as exc:  # noqa: BLE001 - a failed background job must reach a terminal state
            log.warning("Indexing job %s failed (%s)", jid, type(exc).__name__)
            with self.sessions() as db:
                project, job = db.get(Project, pid), db.get(Job, jid)
                if project and project.collection != name:
                    self.cleanup(name, target if archive else None)
                    project.status = "ready" if project.collection else "failed"
                    job.status, job.completed_at, job.stage = (
                        "failed",
                        now(),
                        "Indexing failed",
                    )
                    job.error = (
                        str(exc)
                        if isinstance(exc, (InvalidArchive, ProviderError))
                        else "Indexing failed. Check storage and retry."
                    )
                    db.commit()
        finally:
            if archive:
                archive.unlink(missing_ok=True)
