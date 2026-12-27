import re
from pathlib import PurePosixPath

LANGUAGES = {
    "py": "Python",
    "js": "JavaScript",
    "jsx": "JavaScript",
    "mjs": "JavaScript",
    "cjs": "JavaScript",
    "ts": "TypeScript",
    "tsx": "TSX",
    "go": "Go",
    "java": "Java",
    "rb": "Ruby",
    "rs": "Rust",
    "php": "PHP",
    "cs": "C#",
    "cpp": "C++",
    "c": "C",
    "h": "C",
    "hpp": "C++",
    "kt": "Kotlin",
    "swift": "Swift",
    "md": "Markdown",
    "html": "HTML",
    "css": "CSS",
    "scss": "SCSS",
    "vue": "Vue",
    "sql": "SQL",
    "yaml": "YAML",
    "yml": "YAML",
    "toml": "TOML",
    "json": "JSON",
    "sh": "Shell",
}
IGNORED = {
    "node_modules",
    "venv",
    "env",
    "dist",
    "build",
    "target",
    "vendor",
    "coverage",
    "__pycache__",
    "__macosx",
    "out",
    "bin",
    "obj",
    "storage",
    "secrets",
    "credentials",
    "generated",
}
SECRET = re.compile(
    r"secret|credential|private[-_]?key|service[-_]?account|id_rsa|password|token\.json",
    re.IGNORECASE,
)
TOKEN = re.compile(
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----|AIza[\w-]{30,}|AQ\.[\w-]{35,}|(?:ghp_|github_pat_)[\w-]{22,}"
)


def language(path: PurePosixPath, extra=()) -> str | None:
    if any(
        p.startswith(".") or p.lower() in IGNORED or p.lower() in extra
        for p in path.parts
    ):
        return None
    name = path.name.lower()
    if SECRET.search(name) or name.endswith(
        (".min.js", ".min.css", "-lock.json", ".lock", "env.json")
    ):
        return None
    return LANGUAGES.get(path.suffix.lower()[1:])
