"""Keep structural units intact where possible and bound every fallback window."""

import itertools
from dataclasses import dataclass
from hashlib import sha256
from importlib import import_module

from tree_sitter import Language, Parser

from .ingestion.repository_scanner import File

GRAMMARS = {
    "Python": "python",
    "JavaScript": "javascript",
    "TypeScript": "typescript",
    "TSX": "typescript",
    "Java": "java",
    "Go": "go",
}
LIMIT = 3000


@dataclass(frozen=True)
class Chunk:
    id: str
    path: str
    language: str
    symbol: str
    start: int
    end: int
    text: str


def boundaries(file: File):
    if file.language not in GRAMMARS:
        return {}
    try:
        module = import_module("tree_sitter_" + GRAMMARS[file.language])
        factory = {"TSX": "language_tsx", "TypeScript": "language_typescript"}.get(
            file.language, "language"
        )
        root = (
            Parser(Language(getattr(module, factory)()))
            .parse(file.text.encode())
            .root_node
        )
        if root.has_error:
            return {}
        out = {}

        def visit(node, parent="", depth=0):
            if depth > 20:
                return
            core = node
            if node.type in {"export_statement", "decorated_definition"}:
                core = (
                    node.child_by_field_name("declaration") or node.named_children[-1]
                )
            name = core.child_by_field_name("name")
            if (
                core.type in {"lexical_declaration", "variable_declaration"}
                and core.named_children
            ):
                name = core.named_children[0].child_by_field_name("name")
            label = name.text.decode() if name else core.type
            symbol = (parent + "." + label if parent else label)[:160]
            out[node.start_point.row] = symbol
            body = core.child_by_field_name("body")
            if body and node.end_byte - node.start_byte > LIMIT:
                for child in body.named_children:
                    visit(child, symbol, depth + 1)
            elif body and core.type in {
                "class_definition",
                "class_declaration",
                "interface_declaration",
            }:
                methods = []
                for child in body.named_children:
                    definition = child.child_by_field_name("definition") or child
                    member = definition.child_by_field_name("name")
                    if member and definition.type in {
                        "method_definition",
                        "method_declaration",
                        "method_signature",
                        "function_definition",
                    }:
                        methods.append(member.text.decode())
                if methods:
                    out[node.start_point.row] = (
                        symbol + " (" + ", ".join(methods) + ")"
                    )[:500]

        for node in root.named_children:
            visit(node)
        return out
    except (ValueError, AttributeError, IndexError, ImportError, RuntimeError):
        return {}


def chunks(file: File):
    lines = file.text.split("\n")
    boundaries_by_line = boundaries(file)
    starts = sorted({0, len(lines), *boundaries_by_line})
    for left, right in itertools.pairwise(starts):
        symbol = boundaries_by_line.get(left, "module")
        while right > left and not lines[right - 1].strip():
            right -= 1
        i = left
        while i < right:
            j, size = i, 0
            while j < right and size + len(lines[j]) + bool(j - i) <= LIMIT:
                size += len(lines[j]) + bool(j - i)
                j += 1
            j = max(j, i + 1)
            block = "\n".join(lines[i:j])
            for offset in range(0, len(block), LIMIT):
                text = block[offset : offset + LIMIT]
                if text.strip():
                    key = f"{file.path}\0{i}\0{j}\0{offset}\0{symbol}\0{text}"
                    yield Chunk(
                        sha256(key.encode()).hexdigest(),
                        file.path,
                        file.language,
                        symbol,
                        i + 1,
                        j,
                        text,
                    )
            i = j - 2 if j < right and j - i > 5 else j
