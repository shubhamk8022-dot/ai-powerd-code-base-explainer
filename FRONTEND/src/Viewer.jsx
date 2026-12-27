import React, { useEffect, useRef, useState } from "react";
import Prism from "prismjs";
import "prismjs/components/prism-python";
import "prismjs/components/prism-typescript";
import "prismjs/components/prism-java";
import "prismjs/components/prism-go";
import "prismjs/components/prism-json";
import "prismjs/components/prism-rust";
import "prismjs/components/prism-sql";
import "prismjs/components/prism-bash";
import { Check, Copy, X } from "lucide-react";
import { api } from "./api";

export default function Viewer({ source, base, files, close }) {
  const [code, setCode] = useState(null),
    [copied, copy] = useState(false);
  const active = useRef(null);
  useEffect(() => {
    let current = true;
    setCode(null);
    const file = files.find((f) => f.path === source.path);
    if (!file) {
      setCode({
        text: source.text || "Source unavailable",
        offset: (source.start || 1) - 1,
      });
      return;
    }
    api(base + "/files/" + file.id)
      .then((res) => {
        if (current)
          setCode(
            source.revision && res.revision !== source.revision
              ? { text: source.text, offset: source.start - 1 }
              : { text: res.text, offset: 0 },
          );
      })
      .catch(
        () =>
          current &&
          setCode({
            text: source.text || "Source unavailable",
            offset: (source.start || 1) - 1,
          }),
      );
    return () => {
      current = false;
    };
  }, [source, base, files]);
  useEffect(() => {
    active.current?.scrollIntoView({ block: "center" });
  }, [code]);
  const lang =
    { TSX: "typescript", Shell: "bash", HTML: "markup" }[source.language] ||
    source.language.toLowerCase();
  const syntax = Prism.languages[lang] || Prism.languages.plain;
  return (
    <aside className="viewer">
      <div className="bar">
        <strong>Source</strong>
        <button
          aria-label="Copy code"
          onClick={async () => {
            await navigator.clipboard.writeText(code.text);
            copy(true);
            setTimeout(() => copy(false), 1600);
          }}
          disabled={!code}
        >
          {copied ? <Check /> : <Copy />}
        </button>
        <button onClick={close} aria-label="Close source">
          <X />
        </button>
      </div>
      <div className="filepath">
        {source.path}
        {source.start && (
          <small>
            Lines {source.start}–{source.end}
          </small>
        )}
      </div>
      <div className="lines">
        <pre>
          {code?.text.split("\n").map((line, i) => {
            const n = code.offset + i + 1;
            return (
              <div
                key={i}
                ref={n === source.start ? active : null}
                className={
                  n >= source.start && n <= source.end ? "highlight" : ""
                }
              >
                <i>{n}</i>
                <span
                  dangerouslySetInnerHTML={{
                    __html:
                      line.length < 3000
                        ? Prism.highlight(line, syntax, lang)
                        : Prism.util.encode(line),
                  }}
                />
              </div>
            );
          })}
        </pre>
      </div>
    </aside>
  );
}
