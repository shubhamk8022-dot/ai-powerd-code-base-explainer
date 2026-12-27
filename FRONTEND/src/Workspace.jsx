import React, { useState, useEffect, useRef } from "react";
import {
  ArrowUp,
  ArrowUpRight,
  FileCode2,
  History,
  LoaderCircle,
  MessageSquare,
  Plus,
  RefreshCw,
  Search,
  Upload,
  Files,
  X,
} from "lucide-react";
import Markdown from "react-markdown";
import { api, when } from "./api";
import Viewer from "./Viewer";
import { Brand, LensArt } from "./Artwork";

export default function Workspace({ project: p, cid, refresh, change }) {
  const base = "/projects/" + p.id;
  const [files, setFiles] = useState([]),
    [threads, list] = useState([]),
    [messages, show] = useState([]);
  const [job, track] = useState(null),
    [question, write] = useState(""),
    [error, fail] = useState(""),
    [pending, wait] = useState("");
  const [source, inspect] = useState(null),
    [panel, pane] = useState(""),
    [search, find] = useState("");
  const bottom = useRef(),
    input = useRef(),
    activeThread = useRef(cid);
  activeThread.current = cid;
  const indexing = ["indexing", "queued"].includes(p.status);
  const ready = !!p.indexed_at;
  const sample = p.original_filename === "parcel-tracker.zip";
  const prompts = sample
    ? [
        "How are shipping costs calculated?",
        "What happens when a parcel is delivered?",
        "How are duplicate tracking numbers handled?",
      ]
    : [
        "How is this project structured?",
        "Where does execution start?",
        "Which dependencies does this project use?",
      ];

  useEffect(() => {
    let current = true;
    function check() {
      api(base + "/index-status")
        .then((j) => {
          if (current) track(j);
        })
        .catch((e) => fail(e.message));
    }
    check();
    const timer = indexing ? setInterval(check, 800) : null;
    if (ready)
      api(base + "/files")
        .then((data) => {
          if (current) setFiles(data);
        })
        .catch((e) => fail(e.message));
    return () => {
      current = false;
      clearInterval(timer);
    };
  }, [p.status, p.indexed_at, p.file_count]);
  useEffect(() => {
    let current = true;
    fail("");
    inspect(null);
    pane("");
    show([]);
    api(base + "/conversations")
      .then(list)
      .catch((e) => fail(e.message));
    if (cid)
      api(base + "/conversations/" + cid + "/messages")
        .then((data) => {
          if (current) show(data);
        })
        .catch((e) => fail(e.message));
    return () => {
      current = false;
    };
  }, [cid]);
  useEffect(() => {
    bottom.current?.scrollIntoView({ block: "end" });
  }, [messages, pending]);
  async function send(text) {
    if (!text.trim() || pending || !ready) return;
    wait(text);
    write("");
    fail("");
    pane("");
    try {
      const result = await api(base + "/chat", "POST", {
        question: text,
        conversation_id: cid,
      });
      if (activeThread.current !== cid) return;
      show((prev) => prev.concat(result));
      if (!cid)
        location.hash = "/project/" + p.id + "/" + result[0].conversation_id;
      else list(await api(base + "/conversations"));
    } catch (e) {
      write(text);
      fail(e.message);
    } finally {
      wait("");
    }
  }
  async function reindex() {
    try {
      fail("");
      track(await api(base + "/reindex", "POST"));
      refresh();
    } catch (e) {
      fail(e.message);
    }
  }
  function browse(which) {
    inspect(null);
    pane(which === panel ? "" : which);
    find("");
  }
  function view(value) {
    inspect(value);
    pane("");
  }
  return (
    <div className="work">
      <div className="tools">
        <div>
          <h2>{p.name}</h2>
          <small>
            {p.file_count} files · {p.chunk_count} chunks · {when(p.indexed_at)}
          </small>
        </div>
        <button
          className="outline"
          aria-pressed={panel === "Files"}
          onClick={() => browse("Files")}
        >
          <Files />
          Files
        </button>
        <button
          className="outline"
          aria-pressed={panel === "History"}
          onClick={() => browse("History")}
        >
          <History />
          History
        </button>
        <button
          className="outline"
          title="Re-index snapshot"
          aria-label="Re-index snapshot"
          disabled={!ready || indexing}
          onClick={reindex}
        >
          <RefreshCw className={indexing ? "spin" : ""} />
        </button>
        <button className="outline" onClick={change} disabled={indexing}>
          <Upload />
          Import source
        </button>
        <a
          className="primary"
          href={"#/project/" + p.id}
          onClick={() => {
            show([]);
            inspect(null);
            pane("");
            write("");
            fail("");
          }}
        >
          <Plus />
          New chat
        </a>
      </div>
      {indexing && (
        <div className="progress">
          <LoaderCircle className="spin" />
          {job?.stage || "Queued"}
          <progress value={job?.progress || 0} max="100" />
          {job?.progress || 0}%
        </div>
      )}
      {job?.status === "failed" && !indexing && (
        <div className="error">
          {job.error} {ready ? "The previous index is still available." : ""}
          <button onClick={change}>Import source</button>
        </div>
      )}
      <div className="panes">
        {panel && (
          <aside className="browser">
            <div className="bar">
              <strong>{panel}</strong>
              <button onClick={() => pane("")} aria-label="Close panel">
                <X />
              </button>
            </div>
            {panel === "Files" ? (
              <>
                <label className="search">
                  <Search />
                  <input
                    value={search}
                    onChange={(e) => find(e.target.value)}
                    placeholder="Find a file"
                  />
                </label>
                {files
                  .filter((f) =>
                    f.path.toLowerCase().includes(search.toLowerCase()),
                  )
                  .map((f) => (
                    <button key={f.id} onClick={() => view(f)}>
                      <FileCode2 />
                      {f.path}
                    </button>
                  ))}
                {!files.length && <p>No files indexed.</p>}
              </>
            ) : (
              <>
                {threads.map((c) => (
                  <a
                    className={cid === c.id ? "active" : ""}
                    href={"#/project/" + p.id + "/" + c.id}
                    key={c.id}
                    onClick={() => pane("")}
                  >
                    <MessageSquare />
                    {c.title}
                  </a>
                ))}
                {!threads.length && <p>No chats yet.</p>}
              </>
            )}
          </aside>
        )}
        <section className="chat">
          <div className="messages">
            {!messages.length && !pending && (
              <div className="welcome">
                <LensArt />
                <h2>
                  {ready
                    ? "Ask about " + p.name
                    : indexing
                      ? "Indexing your code…"
                      : "Import your source code"}
                </h2>
                <p>
                  {ready
                    ? "Start with a question or try a suggestion below."
                    : indexing
                      ? "You can leave this page while indexing runs."
                      : "Select a ZIP or folder to start exploring."}
                </p>
                {ready
                  ? prompts.map((q, index) => (
                      <button key={q} onClick={() => send(q)}>
                        <span aria-hidden="true">0{index + 1}</span>
                        {q}
                        <ArrowUpRight />
                      </button>
                    ))
                  : !indexing && (
                      <button className="primary" onClick={change}>
                        Import source
                      </button>
                    )}
              </div>
            )}
            {messages.map((m) =>
              m.role === "user" ? (
                <div className="user" key={m.id}>
                  {m.content}
                </div>
              ) : (
                <div className="answer" key={m.id}>
                  <h3>
                    <Brand />
                    CodeLens
                  </h3>
                  <Markdown
                    skipHtml
                    components={{
                      img: () => null,
                      a: ({ children }) => <span>{children}</span>,
                    }}
                  >
                    {m.content}
                  </Markdown>
                  {!!m.citations.length && (
                    <div className="refs">
                      {m.citations.map((c) => (
                        <button key={c.id} onClick={() => view(c)}>
                          <FileCode2 />
                          {c.path}{" "}
                          <span>
                            L{c.start}–{c.end}
                          </span>
                        </button>
                      ))}
                    </div>
                  )}
                </div>
              ),
            )}
            {pending && (
              <>
                <div className="user">{pending}</div>
                <p className="thinking">
                  <LoaderCircle className="spin" />
                  Reading source code…
                </p>
              </>
            )}
            <div ref={bottom} />
          </div>
          <footer>
            {error && (
              <div className="error">
                {error}
                <button onClick={() => fail("")}>
                  <X />
                </button>
              </div>
            )}
            <form
              className="composer"
              onSubmit={(e) => {
                e.preventDefault();
                send(question);
              }}
            >
              <textarea
                ref={input}
                aria-label="Ask about your codebase"
                rows="2"
                maxLength={4000}
                disabled={!ready || !!pending}
                value={question}
                placeholder="Ask about your codebase…"
                onChange={(e) => write(e.target.value)}
                onKeyDown={(e) => {
                  if (
                    e.key === "Enter" &&
                    !e.shiftKey &&
                    !e.nativeEvent.isComposing
                  ) {
                    e.preventDefault();
                    send(question);
                  }
                }}
              />
              <button
                className="primary"
                aria-label="Send question"
                disabled={!ready || !question.trim() || !!pending}
              >
                <ArrowUp />
              </button>
            </form>
            <small>
              Questions and relevant code are sent to Gemini. Verify answers
              against the sources.
            </small>
          </footer>
        </section>
        {source && (
          <Viewer
            key={source.id}
            source={source}
            base={base}
            files={files}
            close={() => inspect(null)}
          />
        )}
      </div>
    </div>
  );
}
