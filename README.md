# CodeLens

Import a ZIP or local folder, ask questions, and inspect the source behind an answer. This is a single-user development app. It runs on loopback with one FastAPI process, a React client, MySQL and embedded ChromaDB.

## Start the configured checkout

From the repository root run the following command in a Linux terminal. If the app is already open and connected, skip this step.

```bash
.venv/bin/python scripts/dev.py
```

Open [CodeLens](http://127.0.0.1:5187/), [API documentation](http://127.0.0.1:8097/docs) or [API health](http://127.0.0.1:8097/api/v1/health). The launcher checks the project MySQL socket when configured, applies migrations and starts both servers. Ctrl+C stops the app servers. The separate project database stays running until you use `python3 scripts/local_mysql.py stop`.

### First conversation

1. Choose **Open sample** on an empty dashboard or use **New project** to select the included `sample/parcel-tracker` folder.
2. Wait for indexing, then ask “How are shipping costs calculated?”
3. Select the reference to `pricing.py` to inspect the numbered lines. Ask “What would a 2.2 kg express parcel cost?” The sample rounds 2.2 up to 3, then charges $5 + 3 × $2 + $8 = $19.
4. Reload the page or use **History** to reopen the conversation. **Files** opens the indexed file list.
5. Use **Import source** to bring in changes from the original folder or ZIP. The refresh icon rebuilds the stored snapshot. CodeLens does not watch the original folder.

## Fresh installation

Tested with Python 3.12, Node 22, npm and MySQL 8.4. Start in the repository root. Keep your existing `.env` if it has credentials.

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r BACKEND/requirements.txt
npm --prefix FRONTEND ci
test -f .env || cp .env.example .env
chmod 600 .env
```

If using uv instead of pip, run `uv venv --python 3.12 .venv` and `uv pip install -r BACKEND/requirements.txt` for the Python steps. The two sample env filenames contain identical defaults.

### Database

Choose one of the following setups.

**Existing MySQL server.** As an administrator, create a dedicated database and user. Replace the password placeholder locally. Set the matching `MYSQL_*` values in `.env`, and leave `MYSQL_SOCKET` unset for TCP.

```sql
CREATE DATABASE codelens CHARACTER SET utf8mb4;
CREATE USER 'codelens'@'127.0.0.1' IDENTIFIED BY 'replace-with-a-local-password';
GRANT ALL PRIVILEGES ON codelens.* TO 'codelens'@'127.0.0.1';
```

**Private Linux development instance.** With the template database defaults and an empty `MYSQL_PASSWORD`, run `python3 scripts/local_mysql.py`. This requires a MySQL 8 server binary that can use a user-owned data directory. On the Ubuntu setup used for this checkout, the following optional preparation installs an unpacked server in project storage without changing the system service.

```bash
mkdir -p storage/mysql
chmod 700 storage/mysql
(cd storage/mysql && apt download mysql-server-core && dpkg-deb -x mysql-server-core*.deb runtime)
python3 scripts/local_mysql.py
```

The helper creates a private database, generates a password, and writes it and an absolute socket path to the ignored `.env`. Networking is disabled on this instance. Keep the directory and env file private. Update the socket path if moving the checkout. The server log is under `storage/mysql/server.log`.

### Gemini and local storage

Set `GEMINI_API_KEY` in `.env`. The generation model defaults to `gemini-3.5-flash-lite`. Never add the key to a Vite variable. Rotate credentials exposed in chats or logs. Restart after changing settings.

- `EMBEDDING_PROVIDER=local` uses signed hashing of words and code identifiers. It works offline, has no model download, and favors exact names. It can miss synonyms or concepts with little vocabulary overlap.
- `EMBEDDING_PROVIDER=gemini` opts into remote embeddings with `EMBEDDING_MODEL=gemini-embedding-2`. This sends indexed code and search queries to Google. API fees and quotas may apply. Re-index existing projects after changing providers or embedding models.
- Chat always uses Gemini. The app sends the question, up to six recent messages truncated to 1,200 characters each, and up to nine retrieved chunks with paths and line numbers. Only import material you are allowed to share. The local database and extracted code are stored unencrypted.
- ChromaDB initializes automatically under `CHROMA_PERSIST_DIR`. Keep that directory, `REPOSITORY_DIR`, and MySQL together when backing up data. Use distinct directories for temporary uploads and stored repositories. Paths are relative to the repository root unless absolute.

### Run separately

Apply migrations before launching one API worker. Run the frontend command in another terminal.

```bash
.venv/bin/python -m alembic upgrade head
.venv/bin/python -m uvicorn BACKEND.app.main:app --host 127.0.0.1 --port 8097
```

```bash
npm --prefix FRONTEND run dev
```

If a port is occupied, update `VITE_API_BASE_URL`, `FRONTEND_ORIGIN` and the relevant server launch settings together. The health endpoint checks SQL connectivity and reports configuration presence. It does not contact Gemini.

## Architecture

| Area | Responsibility |
| --- | --- |
| `FRONTEND/src` | React dashboard, browser folder packaging, ZIP upload progress, job polling, history, Markdown answers and Prism source display |
| `BACKEND/app/main.py` | Versioned REST API, input validation, origin restrictions and dependency setup |
| `BACKEND/app/db.py` and `BACKEND/migrations` | SQLAlchemy records, relations, queries and Alembic revisions |
| `BACKEND/app/indexing.py` | In-process queue, progress, staging, cleanup and recovery |
| `LLM/src/ingestion` | ZIP validation, selective extraction, file filtering and scanning |
| `LLM/src/chunking.py` | Tree-sitter boundaries, symbols, line offsets, bounded overlapping windows and stable hashes |
| `LLM/src/providers.py` and `vectors.py` | Embedding adapters, Gemini generation, batched vector writes, reuse and cosine search |
| `LLM/src/pipeline.py` and `BACKEND/app/services.py` | Context selection, source validation, follow-up questions and persisted message pairs |

An upload returns a job ID immediately after staging the ZIP. Poll the project's `index-status` route for progress. Tree-sitter identifies source structures without importing or running files. Python, JavaScript/JSX, TypeScript/TSX, Java and Go have structural parsers. Other recognized formats and syntax errors use line windows. Long lines can be split into multiple chunks sharing the original line number.

Each job writes a new Chroma collection. Chunk IDs incorporate path, line positions, symbol and content. Matching IDs reuse vectors from the previous revision when the model matches. The worker verifies the new collection, commits its pointer and file records in MySQL, then discards the prior collection. Failed imports keep the last good snapshot. On startup unfinished jobs are marked failed so the user can retry. A crash between commit and cleanup can leave unused storage.

Search uses both a project-specific collection and a project metadata filter. The model returns numbered evidence IDs. The server resolves these against the supplied context, discards invalid and duplicate numbers, and falls back to an insufficient-evidence response when none remain. A saved citation includes the original snippet and revision. Older citations display the saved excerpt if the indexed revision has changed. Generated prose can still contain errors. Check the cited code.

## Limits and safeguards

- The upload limit is 32 MiB. ZIPs may contain up to 5,000 entries and expand to 128 MiB. Each eligible source file is limited to 1 MiB, with at most 20,000 chunks per project. Browser folder imports use an uncompressed ZIP and share the upload cap.
- Extraction rejects traversal, special files, symlinks, encrypted entries, duplicate source paths and excessive expansion. The browser folder picker supplies a snapshot of files, without ZIP-style symlink metadata. Remove links and sensitive files before selecting a folder.
- Filters skip hidden paths, common build/dependency trees, secret filenames, known key patterns, empty files, binary data and non-UTF-8 text. Add comma-separated directory names with `EXTRA_IGNORED`. Review the source before import. Filters cannot identify every secret and an excluded content match can still exist in the local extracted snapshot.
- No authentication, multi-user access control or public hosting. Keep both servers on loopback. Run one API process because job locks and the queue are process-local. Uploaded code is never executed. Treat generated advice and untrusted repositories with care.

## Verification

```bash
.venv/bin/python -m pytest -q
npm --prefix FRONTEND run build
.venv/bin/python -m alembic check
TEST_MYSQL=1 .venv/bin/python -m pytest -q
```

The default suite uses temporary SQLite and ChromaDB data. The MySQL variant uses the migrated database from the environment, creates temporary test projects and deletes them after the workflow. Prefer a disposable database for testing. Both mock Gemini. The suite covers archive validation, scanning, parsing, stable chunks, provider batching, retrieval isolation, vector reuse, chat, citation bounds, follow-ups, persisted history, re-indexing, rollback and project deletion. The browser walkthrough above checks real Gemini generation separately.
