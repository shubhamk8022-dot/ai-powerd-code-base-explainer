from contextlib import asynccontextmanager

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Response, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import select, text
from starlette.middleware.trustedhost import TrustedHostMiddleware

from LLM.src.ingestion.zip_extractor import MAX_UPLOAD
from LLM.src.providers import Gemini, LocalEmbeddings, ProviderError
from LLM.src.vectors import VectorStore

from . import db
from . import schemas as schema
from .config import ROOT, settings
from .indexing import BUSY, Worker
from .services import chat, conversation_for, project_for


def make_app(cfg=settings, sessions=db.Sessions, generator=None, *, recover=True):
    gemini = generator or Gemini(
        cfg.gemini_api_key.get_secret_value(), cfg.gemini_model, cfg.embedding_model
    )
    encoder = LocalEmbeddings() if cfg.embedding_provider == "local" else gemini

    @asynccontextmanager
    async def lifespan(app):
        app.state.worker = Worker(
            sessions,
            VectorStore(ROOT / cfg.chroma_persist_dir),
            encoder,
            ROOT / cfg.upload_dir,
            ROOT / cfg.repository_dir,
            set(cfg.extra_ignored.lower().split(",")),
        )
        if recover:
            app.state.worker.recover()
        yield
        app.state.worker.executor.shutdown(wait=True)

    app = FastAPI(title="CodeLens", version="1.0", lifespan=lifespan)
    origins = {cfg.frontend_origin, "http://127.0.0.1:5187", "http://localhost:5187"}
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(origins),
        allow_methods=["GET", "POST", "DELETE"],
        allow_headers=["Content-Type"],
    )
    app.add_middleware(
        TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"]
    )

    @app.middleware("http")
    async def limit(request, call_next):
        origin = request.headers.get("origin")
        if (
            origin
            and origin not in origins
            and origin != str(request.base_url).rstrip("/")
        ):
            return JSONResponse({"detail": "Origin not allowed."}, 403)
        if request.method == "POST":
            length = request.headers.get("content-length", "")
            if (
                not length.isdigit()
                or len(length) > 10
                or int(length) > MAX_UPLOAD + 65536
            ):
                return JSONResponse(
                    {"detail": "Provide a content length and a file under 32 MiB."}, 413
                )
        return await call_next(request)

    @app.exception_handler(RequestValidationError)
    async def invalid(request, exc):
        return JSONResponse({"detail": "Invalid input. " + exc.errors()[0]["msg"]}, 422)

    @app.exception_handler(ProviderError)
    async def unavailable(request, exc):
        return JSONResponse({"detail": str(exc)}, 503)

    def session():
        with sessions() as conn:
            yield conn

    connection = Depends(session)
    router = APIRouter(prefix="/api/v1")
    projects = "/projects/{pid}"

    @router.get("/health")
    def health(conn=connection):
        conn.execute(text("SELECT 1"))
        return {
            "status": "ok",
            "model": cfg.gemini_model,
            "embeddings": encoder.model,
            "configured": bool(cfg.gemini_api_key.get_secret_value()),
        }

    @router.get("/projects", response_model=list[schema.ProjectView])
    def projects_list(conn=connection):
        return conn.scalars(
            select(db.Project).order_by(db.Project.created_at.desc())
        ).all()

    @router.post("/projects", status_code=201, response_model=schema.ProjectView)
    def create(data: schema.Name, conn=connection):
        item = db.Project(name=data.name)
        conn.add(item)
        conn.commit()
        return item

    @router.get(projects, response_model=schema.ProjectView)
    def detail(pid: str, conn=connection):
        return project_for(conn, pid)

    @router.delete(projects, status_code=204)
    def remove(pid: str, conn=connection):
        worker = app.state.worker
        with worker.locks[pid]:
            item = project_for(conn, pid)
            if item.status in BUSY:
                raise HTTPException(409, "Wait for indexing to finish before deleting.")
            conn.delete(item)
            conn.commit()
            worker.cleanup(item.collection, worker.repos / item.id)
        return Response(status_code=204)

    @router.post(projects + "/upload", status_code=202, response_model=schema.JobView)
    def upload(pid: str, file: UploadFile, conn=connection):
        worker = app.state.worker
        with worker.locks[pid]:
            return worker.enqueue(conn, project_for(conn, pid), file)

    @router.post(projects + "/reindex", status_code=202, response_model=schema.JobView)
    def reindex(pid: str, conn=connection):
        worker = app.state.worker
        with worker.locks[pid]:
            return worker.enqueue(conn, project_for(conn, pid))

    @router.get(projects + "/index-status", response_model=schema.JobView | None)
    def status(pid: str, conn=connection):
        project_for(conn, pid)
        return db.latest_job(conn, pid)

    @router.get(projects + "/files", response_model=list[schema.FileView])
    def files(pid: str, conn=connection):
        project_for(conn, pid)
        return conn.scalars(
            select(db.Source)
            .where(db.Source.project_id == pid)
            .order_by(db.Source.path)
        ).all()

    @router.get(projects + "/files/{fid}")
    def source(pid: str, fid: str, conn=connection):
        with app.state.worker.locks[pid]:
            project = project_for(conn, pid)
            record = conn.get(db.Source, fid)
            if not record or record.project_id != pid:
                raise HTTPException(404, "File not found.")
            root = app.state.worker.repos / project.location
            path = root / record.path
            if (
                path.is_symlink()
                or not path.resolve().is_relative_to(root.resolve())
                or not path.is_file()
            ):
                raise HTTPException(404, "File unavailable.")
            return {
                "text": path.read_text(encoding="utf-8-sig"),
                "revision": project.collection,
            }

    @router.post(projects + "/chat", response_model=list[schema.MessageView])
    def send(pid: str, data: schema.Question, conn=connection):
        return chat(conn, app.state.worker, gemini, pid, data)

    @router.get(
        projects + "/conversations", response_model=list[schema.ConversationView]
    )
    def threads(pid: str, conn=connection):
        project_for(conn, pid)
        return conn.scalars(
            select(db.Conversation)
            .where(db.Conversation.project_id == pid)
            .order_by(db.Conversation.updated_at.desc())
        ).all()

    @router.get(
        projects + "/conversations/{cid}/messages",
        response_model=list[schema.MessageView],
    )
    def messages(pid: str, cid: str, conn=connection):
        conversation_for(conn, pid, cid)
        return db.history(conn, cid)

    app.include_router(router)
    return app


app = make_app()
