"""Dependency and call-site impact scanner for Python and JS/TS repos.

Runs purely locally using Python's stdlib (`ast` for Python, scope-aware regex for JS/TS),
skipping symlinks, binaries, sensitive filenames, and files matching common credential patterns before indexing.
"""

from __future__ import annotations

import ast
import os
from pathlib import Path
import re
import stat
from typing import Any

SUPPORTED_EXT = {".py", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx"}
SKIP_DIRS = {
    ".git", "node_modules", "dist", "build", "vendor", "__pycache__", ".venv",
    "venv", ".mypy_cache", ".pytest_cache", "coverage", ".next", "secrets",
}
SENSITIVE_NAME_RE = re.compile(
    r"secret|credential|password|token|client_secret|private[_.-]?key|\.env\b",
    re.IGNORECASE,
)
SENSITIVE_CONTENT_RE = re.compile(
    rb"BEGIN [A-Z ]+KEY|sk-[a-zA-Z0-9]{15,}|ghp_[a-zA-Z0-9]{20,}|"
    rb"(?:api[_-]?key|password|secret|token)['\"]?\s*[:=]\s*['\"]?[^\s'\",;]{8,}",
    re.IGNORECASE,
)
MAX_FILE_BYTES = 700_000
MAX_FILES = 1000

JS_DEF_RE = re.compile(
    r"(?:export\s+)?(?:async\s+)?function\s+([A-Za-z_$][A-Za-z0-9_$]*)\s*\(|"
    r"(?:export\s+)?const\s+([A-Za-z_$][A-Za-z0-9_$]*)\s*=\s*(?:async\s*)?\("
)
JS_CALL_RE = re.compile(r"\b([A-Za-z_$][A-Za-z0-9_$]*)\s*\(")
JS_KEYWORDS = {"if", "for", "while", "switch", "catch", "function", "return", "super", "new", "typeof"}


def _safe_read_text(path: Path) -> str | None:
    try:
        st = path.lstat()
        if not stat.S_ISREG(st.st_mode) or st.st_size > MAX_FILE_BYTES:
            return None
        raw = path.read_bytes()
    except OSError:
        return None
    if b"\x00" in raw or SENSITIVE_CONTENT_RE.search(raw):
        return None
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return None


def _scan_python(rel_path: str, source: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    defs: list[dict[str, Any]] = []
    calls: list[dict[str, Any]] = []
    try:
        tree = ast.parse(source, filename=rel_path)
    except SyntaxError:
        return defs, calls

    class _Visitor(ast.NodeVisitor):
        def __init__(self) -> None:
            self.scope_stack: list[str] = ["<module>"]

        def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
            defs.append({"file": rel_path, "line": node.lineno, "symbol": node.name})
            self.scope_stack.append(node.name)
            self.generic_visit(node)
            self.scope_stack.pop()

        def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
            defs.append({"file": rel_path, "line": node.lineno, "symbol": node.name})
            self.scope_stack.append(node.name)
            self.generic_visit(node)
            self.scope_stack.pop()

        def visit_ClassDef(self, node: ast.ClassDef) -> None:
            defs.append({"file": rel_path, "line": node.lineno, "symbol": node.name})
            self.scope_stack.append(node.name)
            self.generic_visit(node)
            self.scope_stack.pop()

        def visit_Call(self, node: ast.Call) -> None:
            callee = None
            if isinstance(node.func, ast.Name):
                callee = node.func.id
            elif isinstance(node.func, ast.Attribute):
                callee = node.func.attr
            if callee:
                calls.append({
                    "file": rel_path,
                    "line": node.lineno,
                    "caller": ".".join(self.scope_stack),
                    "target": callee,
                })
            self.generic_visit(node)

    _Visitor().visit(tree)
    return defs, calls


def _scan_js_ts(rel_path: str, source: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    defs: list[dict[str, Any]] = []
    calls: list[dict[str, Any]] = []
    current_scope = "<module>"
    scope_depth = 0
    brace_depth = 0
    for lineno, line in enumerate(source.splitlines(), start=1):
        def_span: tuple[int, int] | None = None
        m = JS_DEF_RE.search(line)
        if m:
            sym = m.group(1) or m.group(2)
            defs.append({"file": rel_path, "line": lineno, "symbol": sym})
            current_scope = sym
            scope_depth = brace_depth
            def_span = m.span()

        # Walk characters up to each call to track same-line `{` / `}` scope changes accurately
        pos = 0
        for cm in JS_CALL_RE.finditer(line):
            segment = line[pos:cm.start()]
            brace_depth += segment.count("{") - segment.count("}")
            pos = cm.start()
            if brace_depth <= scope_depth and current_scope != "<module>" and (not def_span or cm.start() >= def_span[1]):
                current_scope = "<module>"
                scope_depth = 0
            target = cm.group(1)
            if target in JS_KEYWORDS:
                continue
            if def_span and def_span[0] <= cm.start() < def_span[1]:
                continue
            calls.append({"file": rel_path, "line": lineno, "caller": current_scope, "target": target})

        tail = line[pos:]
        brace_depth += tail.count("{") - tail.count("}")
        if brace_depth <= scope_depth and current_scope != "<module>":
            current_scope = "<module>"
            scope_depth = 0
    return defs, calls


def scan_impact(root: Path, symbol: str | None = None, relative_root: bool = False) -> dict[str, Any]:
    """Scan a project directory for symbol definitions and call-sites."""
    resolved = root.resolve()
    if not resolved.is_dir():
        raise ValueError(f"directory not found: {root}")

    definitions: list[dict[str, Any]] = []
    edges: list[dict[str, Any]] = []
    scanned = 0
    skipped = 0

    for dirpath, dirnames, filenames in os.walk(resolved, followlinks=False):
        current = Path(dirpath)
        dirnames[:] = sorted(
            d for d in dirnames
            if d not in SKIP_DIRS and not d.startswith(".") and not (current / d).is_symlink()
        )
        for fname in sorted(filenames):
            fpath = current / fname
            if fpath.suffix not in SUPPORTED_EXT:
                continue
            if fpath.is_symlink() or ".min." in fname or SENSITIVE_NAME_RE.search(fname):
                skipped += 1
                continue
            if scanned >= MAX_FILES:
                skipped += 1
                continue
            text = _safe_read_text(fpath)
            if text is None:
                skipped += 1
                continue
            scanned += 1
            rel = fpath.relative_to(resolved).as_posix()
            if fpath.suffix == ".py":
                d, c = _scan_python(rel, text)
            else:
                d, c = _scan_js_ts(rel, text)
            definitions.extend(d)
            edges.extend(c)

    if symbol:
        definitions = [d for d in definitions if d["symbol"] == symbol]
        edges = [e for e in edges if e["target"] == symbol]

    affected_files = sorted({d["file"] for d in definitions} | {e["file"] for e in edges})
    return {
        "root": "." if relative_root else str(resolved),
        "symbol": symbol,
        "files_scanned": scanned,
        "files_skipped_safe": skipped,
        "affected_files": affected_files,
        "definitions": definitions,
        "edges": edges,
    }
