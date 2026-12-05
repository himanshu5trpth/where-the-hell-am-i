"""Multi-language static extractors for symbols, imports, calls, ingress, and sinks."""

from __future__ import annotations

import ast
import re
from pathlib import Path

from .models import FileNode, SymbolInfo
from .scanner import classify_layer

# Common ingress and sink patterns used across languages.
HTTP_ROUTE_DECORATOR_RE = re.compile(
    r"(?:app|router|bp|blueprint|api)\.(get|post|put|patch|delete|route)\s*\(\s*['\"]([^'\"]+)['\"]",
    re.IGNORECASE,
)
CLI_DECORATOR_RE = re.compile(r"(?:click|typer|cli|app)\.command", re.IGNORECASE)

DB_WRITE_TOKENS = (
    "insert into",
    "update ",
    "delete from",
    "create table",
    ".execute(",
    ".commit(",
    ".add(",
    ".save(",
    ".insert(",
    ".upsert(",
    ".create(",
    "write_text(",
    "json.dump(",
)
DB_READ_TOKENS = (
    "select ",
    ".fetchone(",
    ".fetchall(",
    ".query(",
    ".find(",
    ".findone(",
    ".findmany(",
    "read_text(",
    "json.load(",
)
HTTP_OUT_TOKENS = (
    "requests.",
    "httpx.",
    "urllib.request",
    "fetch(",
    "axios.",
)

# Regex patterns for JS/TS
JS_IMPORT_RE = re.compile(
    r"""(?:import\s+(?:[\w*\s{},]+from\s+)?['"]([^'"]+)['"]|require\(\s*['"]([^'"]+)['"]\s*\)|export\s+[\w*\s{},]+from\s+['"]([^'"]+)['"])"""
)
JS_FUNC_RE = re.compile(
    r"""(?:export\s+)?(?:default\s+)?(?:async\s+)?(?:function\s+([A-Za-z_$][\w$]*)\s*\(|(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=\s*(?:async\s*)?\([^)]*\)\s*=>|class\s+([A-Za-z_$][\w$]*))"""
)
JS_ROUTE_RE = re.compile(
    r"""(?:app|router|server)\.(get|post|put|patch|delete)\s*\(\s*['"`]([^'"`]+)['"`]\s*,\s*([A-Za-z_$][\w$.]*)?""",
    re.IGNORECASE,
)
JS_CALL_RE = re.compile(r"""\b([A-Za-z_$][\w$]*)\s*\(""")
JS_KEYWORDS = {
    "if", "for", "while", "switch", "catch", "function", "return", "new",
    "typeof", "await", "import", "export", "require", "console", "super",
}

# Regex patterns for Go / Rust / Java / Ruby
GO_IMPORT_RE = re.compile(r'"([^"]+)"')
GO_FUNC_RE = re.compile(r"func\s+(?:\([^)]+\)\s+)?([A-Za-z_]\w*)\s*\(")
RUST_USE_RE = re.compile(r"use\s+([A-Za-z0-9_:]+)")
RUST_FN_RE = re.compile(r"(?:pub\s+)?(?:async\s+)?fn\s+([A-Za-z_]\w*)\s*\(")
GENERIC_FUNC_RE = re.compile(r"\b(?:def|func|fn|function|class|struct)\s+([A-Za-z_]\w*)")


def _extract_excerpt(text: str, max_lines: int = 18) -> str:
    lines = text.splitlines()[:max_lines]
    return "\n".join(lines)


def _detect_sinks_in_text(body: str) -> tuple[list[str], list[str]]:
    lower = body.lower()
    kinds: list[str] = []
    details: list[str] = []
    if any(tok in lower for tok in DB_WRITE_TOKENS):
        kinds.append("db_write")
        details.append("Persists or writes state")
    if any(tok in lower for tok in DB_READ_TOKENS):
        kinds.append("db_read")
        details.append("Reads persisted data")
    if any(tok in lower for tok in HTTP_OUT_TOKENS):
        kinds.append("http_out")
        details.append("Calls external or backend HTTP endpoint")
    if "return (" in body or "jsx" in lower or "<div" in lower or "<form" in lower:
        kinds.append("ui_render")
        details.append("Renders UI markup")
    return kinds, details


def _summarize_file(rel_posix: str, layer: str, symbols: list[SymbolInfo], doc: str) -> str:
    if doc:
        first_line = doc.strip().splitlines()[0].strip()
        if len(first_line) > 120:
            return first_line[:117] + "..."
        return first_line
    names = [s.name for s in symbols[:4]]
    if names:
        return f"{layer.title()} module defining {', '.join(names)}."
    return f"{layer.title()} file ({Path(rel_posix).name})."


def _extract_python(rel_posix: str, text: str, size_bytes: int) -> FileNode:
    loc = len(text.splitlines())
    layer = classify_layer(rel_posix, "python", text)
    imports_raw: list[str] = []
    symbols: list[SymbolInfo] = []
    module_doc = ""
    has_main_guard = False
    has_http_ingress = False
    has_db_sink = False

    try:
        tree = ast.parse(text)
        module_doc = ast.get_docstring(tree) or ""
    except SyntaxError:
        return FileNode(
            path=rel_posix,
            language="python",
            layer=layer,
            loc=loc,
            size_bytes=size_bytes,
            summary=_summarize_file(rel_posix, layer, [], ""),
            excerpt=_extract_excerpt(text),
        )

    lines = text.splitlines()

    # Collect imports
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imports_raw.append(alias.name)
        elif isinstance(node, ast.ImportFrom):
            prefix = "." * node.level
            mod = node.module or ""
            if mod:
                imports_raw.append(f"{prefix}{mod}")
            else:
                for alias in node.names:
                    imports_raw.append(f"{prefix}{alias.name}")

    # Detect if __name__ == "__main__"
    for node in tree.body:
        if isinstance(node, ast.If):
            seg = ast.get_source_segment(text, node.test) or ""
            if "__name__" in seg and "__main__" in seg:
                has_main_guard = True

    def _collect_calls(fn_node: ast.AST) -> list[str]:
        calls: list[str] = []
        seen: set[str] = set()
        for sub in ast.walk(fn_node):
            if isinstance(sub, ast.Call):
                cname = ""
                if isinstance(sub.func, ast.Name):
                    cname = sub.func.id
                elif isinstance(sub.func, ast.Attribute):
                    cname = sub.func.attr
                if cname and cname not in seen:
                    seen.add(cname)
                    calls.append(cname)
        return calls

    def _process_function(fn_node: ast.FunctionDef | ast.AsyncFunctionDef, prefix: str = "") -> SymbolInfo:
        nonlocal has_http_ingress, has_db_sink
        full_name = f"{prefix}{fn_node.name}" if prefix else fn_node.name
        start = getattr(fn_node, "lineno", 1)
        end = getattr(fn_node, "end_lineno", start)
        args = [a.arg for a in fn_node.args.args]
        sig = f"{full_name}({', '.join(args)})"
        doc = ast.get_docstring(fn_node) or ""
        decs: list[str] = []
        ingress_kind = ""
        ingress_detail = ""

        for dec in fn_node.decorator_list:
            dec_src = ast.get_source_segment(text, dec) or ""
            if dec_src:
                decs.append(dec_src)
                m = HTTP_ROUTE_DECORATOR_RE.search(dec_src)
                if m:
                    ingress_kind = "http_route"
                    ingress_detail = f"{m.group(1).upper()} {m.group(2)}"
                    has_http_ingress = True
                elif CLI_DECORATOR_RE.search(dec_src):
                    ingress_kind = "cli_entry"
                    ingress_detail = f"CLI {fn_node.name}"

        if not ingress_kind and fn_node.name in {"main", "cli", "run", "serve"} and (layer == "entrypoint" or has_main_guard):
            ingress_kind = "cli_entry"
            ingress_detail = f"Entrypoint {fn_node.name}()"

        body_slice = "\n".join(lines[max(0, start - 1) : min(len(lines), end)])
        sink_kinds, sink_details = _detect_sinks_in_text(body_slice)
        if any(k in {"db_write", "db_read"} for k in sink_kinds):
            has_db_sink = True

        return SymbolInfo(
            name=full_name,
            kind="route" if ingress_kind == "http_route" else ("method" if prefix else "function"),
            file_path=rel_posix,
            line=start,
            end_line=end,
            signature=sig,
            docstring=doc.splitlines()[0].strip() if doc else "",
            decorators=decs,
            calls=_collect_calls(fn_node),
            ingress_kind=ingress_kind,
            ingress_detail=ingress_detail,
            sink_kinds=sink_kinds,
            sink_details=sink_details,
        )

    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            symbols.append(_process_function(node))
        elif isinstance(node, ast.ClassDef):
            start = getattr(node, "lineno", 1)
            end = getattr(node, "end_lineno", start)
            doc = ast.get_docstring(node) or ""
            symbols.append(
                SymbolInfo(
                    name=node.name,
                    kind="class",
                    file_path=rel_posix,
                    line=start,
                    end_line=end,
                    signature=f"class {node.name}",
                    docstring=doc.splitlines()[0].strip() if doc else "",
                )
            )
            for item in node.body:
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    symbols.append(_process_function(item, prefix=f"{node.name}."))

    # Deduplicate raw imports preserving order
    unique_imports = list(dict.fromkeys(imports_raw))
    is_entry = has_main_guard or layer == "entrypoint" or has_http_ingress

    return FileNode(
        path=rel_posix,
        language="python",
        layer=layer,
        loc=loc,
        size_bytes=size_bytes,
        summary=_summarize_file(rel_posix, layer, symbols, module_doc),
        imports_raw=unique_imports,
        symbols=symbols,
        is_entrypoint=is_entry,
        has_db_sink=has_db_sink,
        has_http_ingress=has_http_ingress,
        excerpt=_extract_excerpt(text),
    )


def _extract_js_ts(rel_posix: str, language: str, text: str, size_bytes: int) -> FileNode:
    lines = text.splitlines()
    loc = len(lines)
    layer = classify_layer(rel_posix, language, text)
    imports_raw: list[str] = []
    symbols: list[SymbolInfo] = []
    has_http_ingress = False
    has_db_sink = False

    for m in JS_IMPORT_RE.finditer(text):
        target = m.group(1) or m.group(2) or m.group(3)
        if target:
            imports_raw.append(target)

    # Extract route declarations like app.post('/api/tasks', createTask)
    for idx, line in enumerate(lines, start=1):
        rm = JS_ROUTE_RE.search(line)
        if rm:
            method, path_str, handler = rm.group(1).upper(), rm.group(2), rm.group(3) or "handler"
            has_http_ingress = True
            window = "\n".join(lines[idx - 1 : min(len(lines), idx + 25)])
            sink_kinds, sink_details = _detect_sinks_in_text(window)
            calls = [c for c in dict.fromkeys(JS_CALL_RE.findall(window)) if c not in JS_KEYWORDS]
            symbols.append(
                SymbolInfo(
                    name=f"{method} {path_str}",
                    kind="route",
                    file_path=rel_posix,
                    line=idx,
                    end_line=min(len(lines), idx + 15),
                    signature=f"{method} {path_str} -> {handler}",
                    calls=calls[:20],
                    ingress_kind="http_route",
                    ingress_detail=f"{method} {path_str}",
                    sink_kinds=sink_kinds,
                    sink_details=sink_details,
                )
            )

    # Extract functions, arrow components, classes
    for idx, line in enumerate(lines, start=1):
        fm = JS_FUNC_RE.search(line)
        if not fm:
            continue
        name = fm.group(1) or fm.group(2) or fm.group(3)
        if not name:
            continue
        window = "\n".join(lines[idx - 1 : min(len(lines), idx + 35)])
        calls = [c for c in dict.fromkeys(JS_CALL_RE.findall(window)) if c not in JS_KEYWORDS and c != name]
        sink_kinds, sink_details = _detect_sinks_in_text(window)
        if any(k in {"db_write", "db_read"} for k in sink_kinds):
            has_db_sink = True
        ingress_kind = ""
        ingress_detail = ""
        if layer == "ui" and ("onClick" in window or "onSubmit" in window or name[0].isupper()):
            ingress_kind = "ui_handler"
            ingress_detail = f"UI component {name}"
        symbols.append(
            SymbolInfo(
                name=name,
                kind="component" if (layer == "ui" and name[0].isupper()) else ("class" if fm.group(3) else "function"),
                file_path=rel_posix,
                line=idx,
                end_line=min(len(lines), idx + 20),
                signature=line.strip()[:90],
                calls=calls[:25],
                ingress_kind=ingress_kind,
                ingress_detail=ingress_detail,
                sink_kinds=sink_kinds,
                sink_details=sink_details,
            )
        )

    unique_imports = list(dict.fromkeys(imports_raw))
    is_entry = layer == "entrypoint" or has_http_ingress or Path(rel_posix).stem.lower() in {"index", "main", "app", "server"}

    return FileNode(
        path=rel_posix,
        language=language,
        layer=layer,
        loc=loc,
        size_bytes=size_bytes,
        summary=_summarize_file(rel_posix, layer, symbols, ""),
        imports_raw=unique_imports,
        symbols=symbols,
        is_entrypoint=is_entry,
        has_db_sink=has_db_sink,
        has_http_ingress=has_http_ingress,
        excerpt=_extract_excerpt(text),
    )


def _extract_generic(rel_posix: str, language: str, text: str, size_bytes: int) -> FileNode:
    lines = text.splitlines()
    loc = len(lines)
    layer = classify_layer(rel_posix, language, text)
    imports_raw: list[str] = []
    symbols: list[SymbolInfo] = []

    if language == "go":
        in_import = False
        for line in lines:
            stripped = line.strip()
            if stripped.startswith("import ("):
                in_import = True
                continue
            if in_import and stripped == ")":
                in_import = False
                continue
            if in_import or stripped.startswith("import "):
                imports_raw.extend(GO_IMPORT_RE.findall(stripped))
        for idx, line in enumerate(lines, start=1):
            m = GO_FUNC_RE.search(line)
            if m:
                name = m.group(1)
                symbols.append(
                    SymbolInfo(
                        name=name,
                        kind="function",
                        file_path=rel_posix,
                        line=idx,
                        signature=line.strip()[:90],
                        ingress_kind="cli_entry" if name == "main" else "",
                        ingress_detail="Go main()" if name == "main" else "",
                    )
                )
    elif language == "rust":
        for line in lines:
            m = RUST_USE_RE.search(line)
            if m:
                imports_raw.append(m.group(1))
        for idx, line in enumerate(lines, start=1):
            m = RUST_FN_RE.search(line)
            if m:
                name = m.group(1)
                symbols.append(
                    SymbolInfo(
                        name=name,
                        kind="function",
                        file_path=rel_posix,
                        line=idx,
                        signature=line.strip()[:90],
                        ingress_kind="cli_entry" if name == "main" else "",
                        ingress_detail="Rust main()" if name == "main" else "",
                    )
                )
    else:
        for idx, line in enumerate(lines, start=1):
            m = GENERIC_FUNC_RE.search(line)
            if m:
                symbols.append(
                    SymbolInfo(
                        name=m.group(1),
                        kind="function",
                        file_path=rel_posix,
                        line=idx,
                        signature=line.strip()[:90],
                    )
                )

    sink_kinds, _ = _detect_sinks_in_text(text)
    has_db_sink = any(k in {"db_write", "db_read"} for k in sink_kinds)

    return FileNode(
        path=rel_posix,
        language=language,
        layer=layer,
        loc=loc,
        size_bytes=size_bytes,
        summary=_summarize_file(rel_posix, layer, symbols, ""),
        imports_raw=list(dict.fromkeys(imports_raw)),
        symbols=symbols,
        is_entrypoint=(layer == "entrypoint" or any(s.name == "main" for s in symbols)),
        has_db_sink=has_db_sink,
        excerpt=_extract_excerpt(text),
    )


def extract_file_node(abs_path: Path, rel_posix: str, language: str) -> FileNode:
    try:
        text = abs_path.read_text(encoding="utf-8", errors="replace")
        size_bytes = abs_path.stat().st_size
    except OSError:
        text = ""
        size_bytes = 0

    if language == "python":
        return _extract_python(rel_posix, text, size_bytes)
    if language in {"javascript", "typescript"}:
        return _extract_js_ts(rel_posix, language, text, size_bytes)
    return _extract_generic(rel_posix, language, text, size_bytes)
