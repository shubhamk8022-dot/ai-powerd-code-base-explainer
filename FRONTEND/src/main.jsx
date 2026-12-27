import React, { useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  PanelLeft,
  ChevronRight,
  FolderKanban,
  Settings2,
  BookOpen,
  Plus,
  X,
  FileArchive,
  FolderOpen,
  ArrowUpRight,
  MessageSquareText,
  Search,
  Trash2,
  LoaderCircle,
  AlertCircle,
  ArrowRight,
  Folder,
  Monitor,
  Upload,
  CodeXml,
  CloudUpload,
} from "lucide-react";
import "@fontsource-variable/inter";
import "@fontsource/ibm-plex-mono/400.css";
import { api, apiRoot, pack, upload, example, when } from "./api";
import { Brand, FolderArt, LensArt } from "./Artwork";
import Workspace from "./Workspace";
import "./style.css";

function Modal({ title, close, children }) {
  const ref = useRef();
  useEffect(() => {
    ref.current.showModal();
  }, []);
  return (
    <dialog
      ref={ref}
      onCancel={(e) => {
        e.preventDefault();
        close();
      }}
      onClick={(e) => {
        if (e.target === ref.current) close();
      }}
    >
      <section>
        <div className="bar">
          <h2>{title}</h2>
          <button onClick={close} aria-label="Close">
            <X />
          </button>
        </div>
        {children}
      </section>
    </dialog>
  );
}

function Dashboard({ projects, start, choose, sample, remove, drop }) {
  const [query, search] = useState(""),
    [drag, setDrag] = useState(false);
  const shown = projects.filter((p) =>
    p.name.toLowerCase().includes(query.toLowerCase()),
  );
  return (
    <div className="page">
      <div className="heading">
        <div>
          <h1>Projects</h1>
          <p>Manage your codebases and explore them with AI.</p>
        </div>
        <button className="primary" onClick={() => start()}>
          <Plus />
          New project
        </button>
      </div>
      {!projects.length ? (
        <>
          <div
            className={"empty " + (drag ? "drag" : "")}
            onDragOver={(e) => {
              e.preventDefault();
              setDrag(true);
            }}
            onDragLeave={() => setDrag(false)}
            onDrop={(e) => {
              e.preventDefault();
              setDrag(false);
              drop(e.dataTransfer.files[0]);
            }}
          >
            <FolderArt />
            <h2>Add your first project</h2>
            <p>Drag and drop a ZIP file here or select a local folder.</p>
            <div className="actions">
              <button className="primary" onClick={() => choose("zip")}>
                <Upload />
                Upload ZIP
              </button>
              <button className="outline" onClick={() => choose("folder")}>
                <FolderOpen />
                Select folder
              </button>
            </div>
            <small>Maximum upload size 32 MB</small>
          </div>
          <div className="sample">
            <div className="tile">
              <CodeXml />
            </div>
            <div>
              <h3>Explore a sample project</h3>
              <p>Try CodeLens with a small Python parcel tracker.</p>
            </div>
            <button className="outline" onClick={sample}>
              Open sample <ArrowUpRight />
            </button>
          </div>
        </>
      ) : (
        <>
          <div className="project-filter">
            <span>
              {shown.length}{" "}
              {shown.length === 1 ? "repository" : "repositories"}
            </span>
            <label className="search">
              <Search />
              <input
                placeholder="Search projects"
                value={query}
                onChange={(e) => search(e.target.value)}
              />
            </label>
          </div>
          <div className="grid">
            {shown.map((p) => (
              <article key={p.id}>
                <a href={"#/project/" + p.id}>
                  <LensArt />
                  <div className="bar">
                    <span className="tile">
                      <Folder />
                    </span>
                    <span className={"status " + p.status}>
                      {p.status === "ready" ? "Indexed" : p.status}
                    </span>
                  </div>
                  <h3>{p.name}</h3>
                  <p title={Object.keys(p.languages).join(", ")}>
                    {p.file_count} {p.file_count === 1 ? "file" : "files"} ·{" "}
                    {Object.keys(p.languages).length > 2
                      ? Object.keys(p.languages).length + " languages"
                      : Object.keys(p.languages).join(", ") ||
                        "No sources indexed"}
                  </p>
                  <div className="cardFoot">
                    <small>
                      {p.indexed_at
                        ? "Indexed " + when(p.indexed_at)
                        : "Created " + when(p.created_at)}
                    </small>
                    <ArrowRight />
                  </div>
                </a>
                <button
                  aria-label={"Delete " + p.name}
                  className="delete"
                  onClick={() => remove(p)}
                >
                  <Trash2 />
                </button>
              </article>
            ))}
          </div>
          {!shown.length && <p>No projects match your search.</p>}
        </>
      )}
    </div>
  );
}

function Conversations({ projects }) {
  const [threads, set] = useState(null),
    [error, fail] = useState("");
  useEffect(() => {
    Promise.all(
      projects.map(async (p) =>
        (await api("/projects/" + p.id + "/conversations")).map((c) => ({
          ...c,
          name: p.name,
        })),
      ),
    )
      .then((rows) =>
        set(
          rows.flat().sort((a, b) => b.updated_at.localeCompare(a.updated_at)),
        ),
      )
      .catch((e) => fail(e.message));
  }, [projects]);
  return (
    <div className="page">
      <h1>Conversations</h1>
      <p>Pick up where you left off across your projects.</p>
      <div className="threads">
        {error ||
          threads?.map((c) => (
            <a key={c.id} href={"#/project/" + c.project_id + "/" + c.id}>
              <MessageSquareText />
              <div>
                <strong>{c.title}</strong>
                <small>
                  {c.name} · {when(c.updated_at)}
                </small>
              </div>
              <ChevronRight />
            </a>
          ))}
        {!threads?.length && !error && (
          <p>{threads ? "Your saved chats will appear here." : "Loading…"}</p>
        )}
      </div>
    </div>
  );
}

function App() {
  const [path, route] = useState(location.hash),
    [projects, setProjects] = useState([]),
    [health, status] = useState(null);
  const [loading, load] = useState(true),
    [error, fail] = useState(""),
    [mobile, toggle] = useState(false);
  const [revision, refreshWorkspace] = useState(0);
  const [modal, open] = useState(""),
    [target, setTarget] = useState(null),
    [file, select] = useState(null);
  const [name, rename] = useState(""),
    [progress, update] = useState(null),
    [problem, warn] = useState("");
  const zip = useRef(),
    directory = useRef();
  const [, view, pid, cid] = path.split("/");
  const project = projects.find((p) => p.id === pid);
  async function refresh() {
    try {
      const [data, service] = await Promise.all([
        api("/projects"),
        api("/health"),
      ]);
      setProjects(data);
      status(service);
      fail("");
    } catch (e) {
      status(null);
      fail(e.message);
    } finally {
      load(false);
    }
  }
  useEffect(() => {
    refresh();
    const change = () => {
      route(location.hash);
      toggle(false);
      refresh();
    };
    window.addEventListener("hashchange", change);
    return () => window.removeEventListener("hashchange", change);
  }, []);
  useEffect(() => {
    const busy = projects.some((p) =>
      ["queued", "indexing"].includes(p.status),
    );
    if (busy || !health) {
      const timer = setInterval(refresh, busy ? 1100 : 5000);
      return () => clearInterval(timer);
    }
  }, [projects, health]);
  useEffect(() => {
    document.title =
      (project?.name || (view === "chats" ? "Conversations" : "Projects")) +
      " · CodeLens";
  }, [project, view]);

  function start(p = null) {
    setTarget(p);
    select(null);
    rename(p?.name || "");
    warn("");
    open("import");
  }
  function choose(kind) {
    (kind === "folder" ? directory : zip).current.click();
  }
  function drop(f) {
    if (!f) return;
    if (modal !== "import") start();
    if (!/\.zip$/i.test(f.name) || f.size > 32 * 1024 ** 2) {
      warn("Choose a ZIP file up to 32 MB.");
      select(null);
      return;
    }
    select(f);
    warn("");
    if (!name || modal !== "import")
      rename(f.name.replace(/\.zip$/i, "").slice(0, 100));
  }
  async function folder(list) {
    if (!list.length) return;
    if (modal !== "import") start();
    update("Preparing folder…");
    try {
      drop(await pack(list));
    } catch (e) {
      warn(e.message);
    } finally {
      update(null);
    }
  }
  async function submit(file, name, target) {
    update("Creating project…");
    warn("");
    try {
      const p = target || (await api("/projects", "POST", { name }));
      setTarget(p);
      update("Uploading…");
      await upload(p.id, file, (n) => update("Uploading " + n + "%"));
      refreshWorkspace((prev) => prev + 1);
      open("");
      await refresh();
      location.hash = "/project/" + p.id;
    } catch (e) {
      warn(e.message);
      open("import");
      refresh();
    } finally {
      update(null);
    }
  }
  function sample() {
    start();
    const data = example();
    select(data);
    rename("parcel-tracker");
    submit(data, "parcel-tracker", null);
  }
  async function remove() {
    try {
      await api("/projects/" + target.id, "DELETE");
      open("");
      location.hash = "/";
      refresh();
    } catch (e) {
      warn(e.message);
    }
  }
  const here = view === "chats" ? "Conversations" : "Projects";
  return (
    <div className={"shell " + (mobile ? "toggle" : "")}>
      <input
        hidden
        ref={zip}
        type="file"
        accept=".zip"
        onChange={(e) => {
          drop(e.target.files[0]);
          e.target.value = "";
        }}
      />
      <input
        hidden
        ref={directory}
        type="file"
        webkitdirectory=""
        multiple
        onChange={(e) => {
          folder([...e.target.files]);
          e.target.value = "";
        }}
      />
      <div className="scrim" onClick={() => toggle(false)} />
      <nav>
        <a className="logo" href="#/">
          <Brand />
          CodeLens
        </a>
        <div className="navGroup">
          <small>Workspace</small>
          <a
            className={view !== "chats" ? "active" : ""}
            href="#/"
            onClick={() => toggle(false)}
          >
            <FolderKanban />
            Projects
          </a>
          <a
            className={view === "chats" ? "active" : ""}
            href="#/chats"
            onClick={() => toggle(false)}
          >
            <MessageSquareText />
            Conversations
          </a>
        </div>
        <div className="navGroup recent">
          <small>Recent projects</small>
          {projects.slice(0, 6).map((p) => (
            <a
              className={p.id === pid ? "current" : ""}
              key={p.id}
              href={"#/project/" + p.id}
            >
              <Folder />
              <span>{p.name}</span>
            </a>
          ))}
          {!projects.length && <p>No recent projects</p>}
        </div>
        <div className="navGroup foot">
          <button onClick={() => open("settings")}>
            <Settings2 />
            Settings
          </button>
          <button onClick={() => open("guide")}>
            <BookOpen />
            Help & docs
          </button>
        </div>
        <div className="local">
          <div>
            <Monitor />
          </div>
          <section>
            <strong>Local workspace</strong>
            <small>On this computer</small>
          </section>
        </div>
      </nav>
      <main>
        <header>
          <button aria-label="Toggle sidebar" onClick={() => toggle(!mobile)}>
            <PanelLeft />
          </button>
          <b />
          <span>Workspace</span>
          <ChevronRight />
          <a href={view === "chats" ? "#/chats" : "#/"}>{here}</a>
          {project && (
            <>
              <ChevronRight />
              <strong>{project.name}</strong>
            </>
          )}
          <div className={"online " + (!health ? "off" : "")}>
            <i />
            {health ? "API connected" : loading ? "Connecting" : "Offline"}
          </div>
        </header>
        {error && (
          <div className="error">
            <AlertCircle />
            {error} <button onClick={refresh}>Retry</button>
          </div>
        )}
        {loading ? (
          <div className="center">
            <LoaderCircle className="spin" />
          </div>
        ) : view === "chats" ? (
          <Conversations projects={projects} />
        ) : view === "project" ? (
          project ? (
            <Workspace
              key={pid + revision}
              project={project}
              cid={cid}
              refresh={refresh}
              change={() => start(project)}
            />
          ) : (
            <div className="page">
              Project unavailable. <a href="#/">View projects</a>
            </div>
          )
        ) : (
          <Dashboard
            {...{ projects, start, choose, sample, drop }}
            remove={(p) => {
              setTarget(p);
              warn("");
              open("delete");
            }}
          />
        )}
      </main>
      {modal === "import" && (
        <Modal
          title={target ? "Import source" : "New project"}
          close={() => {
            if (progress === null) open("");
          }}
        >
          <form
            onSubmit={(e) => {
              e.preventDefault();
              submit(file, name.trim(), target);
            }}
          >
            <label>
              Project name
              <input
                value={name}
                onChange={(e) => rename(e.target.value)}
                disabled={!!target}
                required
                maxLength={100}
                placeholder="e.g. storefront-api"
              />
            </label>
            <div
              className="picker"
              onDragOver={(e) => e.preventDefault()}
              onDrop={(e) => {
                e.preventDefault();
                drop(e.dataTransfer.files[0]);
              }}
            >
              {file ? (
                <>
                  <FileArchive />
                  <strong>{file.name}</strong>
                  <button type="button" onClick={() => select(null)}>
                    Change file
                  </button>
                </>
              ) : (
                <>
                  <CloudUpload />
                  <strong>Drop a ZIP file here</strong>
                  <div className="actions">
                    <button
                      type="button"
                      className="outline"
                      onClick={() => choose("zip")}
                    >
                      Browse ZIP
                    </button>
                    <button
                      className="outline"
                      type="button"
                      onClick={() => choose("folder")}
                    >
                      Select folder
                    </button>
                  </div>
                </>
              )}
            </div>
            <p className="note">
              {target?.indexed_at
                ? "This replaces the indexed snapshot after a successful import. "
                : ""}
              Up to 32 MB. Remove secrets before importing.{" "}
              {health?.embeddings.startsWith("gemini:")
                ? "Indexing sends source chunks to Gemini."
                : "Indexing runs locally."}{" "}
              Asking a question sends relevant code to Gemini.
            </p>
            {problem && <div className="error">{problem}</div>}
            <button
              className="primary"
              disabled={!file || !name.trim() || progress !== null}
            >
              {progress !== null ? (
                <>
                  <LoaderCircle className="spin" />
                  {progress}
                </>
              ) : (
                <>
                  <Plus />
                  {target ? "Import and index" : "Create project"}
                </>
              )}
            </button>
          </form>
        </Modal>
      )}
      {modal === "delete" && (
        <Modal title="Delete project?" close={() => open("")}>
          <p>
            Remove {target.name}, its imported files, index and conversations
            from this workspace? This cannot be undone.
          </p>
          {problem && <p>{problem}</p>}
          <div className="actions">
            <button className="outline" onClick={() => open("")}>
              Cancel
            </button>
            <button className="danger" onClick={remove}>
              Delete project
            </button>
          </div>
        </Modal>
      )}
      {modal === "settings" && (
        <Modal title="Workspace settings" close={() => open("")}>
          <p>
            Configured in the root .env file. Restart the API to apply changes.
          </p>
          <dl>
            {Object.entries({
              API: apiRoot,
              "Chat model": health?.model,
              "Gemini key": health?.configured ? "Configured" : "Missing",
              Embeddings: health?.embeddings,
              Storage: "MySQL + ChromaDB",
            }).map(([k, v]) => (
              <div key={k}>
                <dt>{k}</dt>
                <dd>{v || "Unavailable"}</dd>
              </div>
            ))}
          </dl>
          <p className="note">
            Repository snapshots stay on this computer. Questions, recent
            messages and retrieved snippets go to Gemini. Remote embeddings also
            send source chunks during indexing.
          </p>
        </Modal>
      )}
      {modal === "guide" && (
        <Modal title="Using CodeLens" close={() => open("")}>
          <h3>1. Import a project</h3>
          <p>
            Choose a ZIP or a folder with source code. Remove credentials and
            private files first. CodeLens reads a snapshot and never runs the
            project.
          </p>
          <h3>2. Ask a question</h3>
          <p>
            Open an indexed project and ask about a function or workflow. Select
            a source reference to inspect the cited lines.
          </p>
          <h3>3. Keep sources up to date</h3>
          <p>
            Use Import source for a newer snapshot. Re-index rebuilds the
            current one. Past citations retain their original snippets.
          </p>
          <a
            className="outline"
            target="_blank"
            rel="noreferrer"
            href={apiRoot.replace("/api/v1", "/docs")}
          >
            API documentation <ArrowUpRight />
          </a>
        </Modal>
      )}
    </div>
  );
}
createRoot(document.getElementById("root")).render(<App />);
