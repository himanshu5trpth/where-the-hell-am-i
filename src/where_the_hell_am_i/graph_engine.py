"""Dual graph builder (file import graph + symbol call graph), centrality, cycles, and pathfinding."""

from __future__ import annotations

from collections import Counter, defaultdict, deque
from pathlib import Path, PurePosixPath

from .extractors import extract_file_node
from .models import CallEdge, CodebaseGraph, ConnectionReport, FileNode, ImportEdge
from .scanner import LAYER_DESCRIPTIONS, scan_repository
from .voice import pick_verdict


def _build_module_lookup(file_paths: list[str]) -> dict[str, str]:
    """Map dotted/slash module specifiers to relative POSIX file paths."""
    lookup: dict[str, str] = {}
    for rel in file_paths:
        p = PurePosixPath(rel)
        no_ext = str(p.with_suffix(""))
        dotted = no_ext.replace("/", ".")
        lookup[rel] = rel
        lookup[no_ext] = rel
        lookup[dotted] = rel
        # Strip leading src/ or app/ or lib/ for Python/JS package imports
        parts = p.parts
        if len(parts) > 1 and parts[0] in {"src", "lib", "app", "backend", "frontend"}:
            sub_no_ext = "/".join(parts[1:])
            sub_no_ext = str(PurePosixPath(sub_no_ext).with_suffix(""))
            lookup[sub_no_ext] = rel
            lookup[sub_no_ext.replace("/", ".")] = rel
        # Package __init__.py or index.{ts,tsx,js,jsx}
        if p.stem in {"__init__", "index"} and len(parts) > 1:
            parent_str = str(p.parent)
            lookup[parent_str] = rel
            lookup[parent_str.replace("/", ".")] = rel
            if parts[0] in {"src", "lib", "app", "backend", "frontend"} and len(parts) > 2:
                sub_parent = "/".join(parts[1:-1])
                lookup[sub_parent] = rel
                lookup[sub_parent.replace("/", ".")] = rel
        # Stem fallback if unique
        lookup.setdefault(p.stem, rel)
    return lookup


def _resolve_import(source_rel: str, raw_import: str, lookup: dict[str, str], all_files: set[str]) -> str | None:
    if not raw_import:
        return None
    src_parent = PurePosixPath(source_rel).parent

    # Python relative import like ".models" or "..utils.helpers"
    if raw_import.startswith(".") and not raw_import.startswith(("./", "../")):
        dots = len(raw_import) - len(raw_import.lstrip("."))
        remainder = raw_import[dots:]
        base = src_parent
        for _ in range(max(0, dots - 1)):
            base = base.parent
        rel_target = remainder.replace(".", "/") if remainder else ""
        candidate_base = f"{base}/{rel_target}".strip("/") if str(base) != "." else rel_target
        for key in (
            candidate_base,
            f"{candidate_base}.py",
            f"{candidate_base}/__init__.py",
            candidate_base.replace("/", "."),
        ):
            if key in lookup:
                return lookup[key]
            if key in all_files:
                return key
        return None

    # JS/TS relative import like "./api" or "../services/tasks"
    if raw_import.startswith(("./", "../")):
        joined = PurePosixPath(src_parent, raw_import)
        # Normalize .. segments manually
        norm_parts: list[str] = []
        for part in joined.parts:
            if part in {"", "."}:
                continue
            if part == "..":
                if norm_parts:
                    norm_parts.pop()
            else:
                norm_parts.append(part)
        norm = "/".join(norm_parts)
        for ext in ("", ".ts", ".tsx", ".js", ".jsx", ".mjs", ".py", "/index.ts", "/index.tsx", "/index.js", "/index.jsx"):
            cand = f"{norm}{ext}"
            if cand in all_files:
                return cand
            if cand in lookup:
                return lookup[cand]
        return None

    # Absolute / package import
    cleaned = raw_import.lstrip("@/")
    candidates = [
        cleaned,
        cleaned.replace(".", "/"),
        cleaned.replace("::", "/"),
    ]
    # Also try dropping the last attribute segment for `from pkg.mod import func`
    if "." in cleaned:
        parent_mod = cleaned.rsplit(".", 1)[0]
        candidates.append(parent_mod)
        candidates.append(parent_mod.replace(".", "/"))
    for cand in candidates:
        if cand in lookup:
            target = lookup[cand]
            if target != source_rel:
                return target
    return None


def _detect_cycles(adj: dict[str, list[str]]) -> list[list[str]]:
    """Find strongly connected components of size >= 2 using Tarjan's algorithm."""
    index_counter = 0
    stack: list[str] = []
    on_stack: set[str] = set()
    indices: dict[str, int] = {}
    lowlinks: dict[str, int] = {}
    cycles: list[list[str]] = []

    def strongconnect(node: str) -> None:
        nonlocal index_counter
        indices[node] = index_counter
        lowlinks[node] = index_counter
        index_counter += 1
        stack.append(node)
        on_stack.add(node)

        for nxt in adj.get(node, []):
            if nxt not in indices:
                strongconnect(nxt)
                lowlinks[node] = min(lowlinks[node], lowlinks[nxt])
            elif nxt in on_stack:
                lowlinks[node] = min(lowlinks[node], indices[nxt])

        if lowlinks[node] == indices[node]:
            scc: list[str] = []
            while True:
                w = stack.pop()
                on_stack.remove(w)
                scc.append(w)
                if w == node:
                    break
            if len(scc) >= 2:
                cycles.append(sorted(scc))

    for n in sorted(adj.keys()):
        if n not in indices:
            strongconnect(n)
    return cycles


def build_codebase_graph(
    root_path: str | Path,
    *,
    max_files: int = 500,
    exclude_patterns: list[str] | None = None,
    layer_filter: str | None = None,
) -> CodebaseGraph:
    """Scan a repository and build the complete file + symbol codebase graph."""
    root = Path(root_path).resolve()
    scanned, skipped = scan_repository(
        root,
        max_files=max_files,
        exclude_patterns=exclude_patterns,
        layer_filter=layer_filter,
    )

    files: dict[str, FileNode] = {}
    for abs_path, rel_posix, lang in scanned:
        files[rel_posix] = extract_file_node(abs_path, rel_posix, lang)

    all_paths = sorted(files.keys())
    all_set = set(all_paths)
    lookup = _build_module_lookup(all_paths)

    import_edges: list[ImportEdge] = []
    seen_import_pairs: set[tuple[str, str]] = set()
    adj_out: dict[str, list[str]] = {p: [] for p in all_paths}
    adj_in: dict[str, list[str]] = {p: [] for p in all_paths}

    for rel_posix, fnode in files.items():
        for raw_imp in fnode.imports_raw:
            target = _resolve_import(rel_posix, raw_imp, lookup, all_set)
            if target and target != rel_posix and (rel_posix, target) not in seen_import_pairs:
                seen_import_pairs.add((rel_posix, target))
                import_edges.append(ImportEdge(source=rel_posix, target=target, raw_import=raw_imp))
                adj_out[rel_posix].append(target)
                adj_in[target].append(rel_posix)

    for rel_posix, fnode in files.items():
        fnode.imports_resolved = sorted(adj_out[rel_posix])
        fnode.imported_by = sorted(adj_in[rel_posix])
        fnode.fan_out = len(fnode.imports_resolved)
        fnode.fan_in = len(fnode.imported_by)

    # Build symbol index for cross-file call graph
    symbol_index: dict[str, list[tuple[str, str]]] = defaultdict(list)
    for rel_posix, fnode in files.items():
        for sym in fnode.symbols:
            short = sym.name.split(".")[-1]
            symbol_index[sym.name].append((rel_posix, sym.name))
            if short != sym.name:
                symbol_index[short].append((rel_posix, sym.name))

    call_edges: list[CallEdge] = []
    seen_calls: set[tuple[str, str, str, str]] = set()
    for rel_posix, fnode in files.items():
        imported_set = set(fnode.imports_resolved) | {rel_posix}
        for sym in fnode.symbols:
            for callee_name in sym.calls:
                candidates = symbol_index.get(callee_name, [])
                if not candidates:
                    continue
                # Prefer symbols in directly imported files or same file
                preferred = [c for c in candidates if c[0] in imported_set]
                chosen = preferred[0] if preferred else (candidates[0] if len(candidates) == 1 else None)
                if not chosen:
                    continue
                c_file, c_sym = chosen
                if c_file == rel_posix and c_sym == sym.name:
                    continue
                key = (rel_posix, sym.name, c_file, c_sym)
                if key not in seen_calls:
                    seen_calls.add(key)
                    call_edges.append(
                        CallEdge(
                            caller_file=rel_posix,
                            caller_symbol=sym.name,
                            callee_file=c_file,
                            callee_symbol=c_sym,
                            line=sym.line,
                        )
                    )

    # Centrality (simple iterative PageRank on reverse import edges: high fan-in = high weight)
    n = max(1, len(all_paths))
    scores: dict[str, float] = {p: 1.0 / n for p in all_paths}
    damping = 0.85
    for _ in range(12):
        next_scores: dict[str, float] = {}
        for p in all_paths:
            incoming_sum = 0.0
            for importer in adj_in[p]:
                deg = max(1, len(adj_out[importer]))
                incoming_sum += scores[importer] / deg
            next_scores[p] = (1.0 - damping) / n + damping * incoming_sum
        scores = next_scores

    max_score = max(scores.values(), default=1.0) or 1.0
    for p, fnode in files.items():
        fnode.centrality = scores[p] / max_score

    cycles = _detect_cycles(adj_out)

    entrypoints = [
        p
        for p in all_paths
        if files[p].is_entrypoint and files[p].layer != "test"
    ]
    if not entrypoints:
        entrypoints = [
            p
            for p in all_paths
            if files[p].layer not in {"test", "config"} and files[p].fan_in == 0 and files[p].fan_out > 0
        ][:5]

    orphans = [
        p
        for p in all_paths
        if files[p].fan_in == 0
        and not files[p].is_entrypoint
        and files[p].layer not in {"test", "config"}
        and not p.endswith("__init__.py")
    ]
    for p in orphans:
        files[p].is_orphan = True

    hotspots = sorted(
        [p for p in all_paths if files[p].layer != "test"],
        key=lambda p: (files[p].fan_in, files[p].centrality, files[p].loc),
        reverse=True,
    )[:5]

    # Recommended reading order: entrypoints first, then highest-centrality hubs
    reading_order: list[str] = []
    for p in entrypoints[:3] + hotspots:
        if p not in reading_order:
            reading_order.append(p)
    reading_order = reading_order[:6]

    lang_counts = dict(Counter(f.language for f in files.values()).most_common())
    layer_counts = dict(Counter(f.layer for f in files.values()).most_common())
    total_loc = sum(f.loc for f in files.values())

    # Architecture health score (0-100)
    penalty = 0
    penalty += min(30, len(cycles) * 12)
    if all_paths:
        orphan_ratio = len(orphans) / max(1, len(all_paths))
        penalty += min(20, int(orphan_ratio * 40))
    god_files = [p for p in all_paths if files[p].fan_out >= 15 or files[p].loc >= 800]
    penalty += min(20, len(god_files) * 5)
    health_score = max(15, 100 - penalty)
    verdict_title, _ = pick_verdict(health_score)

    return CodebaseGraph(
        root=str(root),
        repo_name=root.name,
        files=files,
        import_edges=import_edges,
        call_edges=call_edges,
        cycles=cycles,
        orphans=orphans,
        entrypoints=entrypoints,
        reading_order=reading_order,
        hotspots=hotspots,
        language_counts=lang_counts,
        layer_counts=layer_counts,
        total_loc=total_loc,
        health_score=health_score,
        health_verdict=verdict_title,
        skipped_files=skipped,
    )


def _match_target(graph: CodebaseGraph, query: str) -> tuple[str, str, str]:
    """Resolve user query to (kind, file_path, display_target)."""
    norm = query.replace("\\", "/").strip()
    if norm in graph.files:
        return "file", norm, norm

    # Suffix or basename match on files
    file_matches = [p for p in graph.files if p.endswith(norm) or PurePosixPath(p).name == norm or PurePosixPath(p).stem == norm]
    if file_matches:
        best = sorted(file_matches, key=len)[0]
        return "file", best, best

    # File::symbol format
    if "::" in norm:
        f_part, s_part = norm.split("::", 1)
        _, f_match, _ = _match_target(graph, f_part)
        if f_match in graph.files:
            for sym in graph.files[f_match].symbols:
                if sym.name == s_part or sym.name.endswith(f".{s_part}"):
                    return "symbol", f_match, sym.qualified_id

    # Symbol name search across repo
    for rel, fnode in graph.files.items():
        for sym in fnode.symbols:
            if sym.name == norm or sym.name.split(".")[-1] == norm:
                return "symbol", rel, sym.qualified_id

    # Substring fallback on file paths
    partial = [p for p in graph.files if norm.lower() in p.lower()]
    if partial:
        best = sorted(partial, key=len)[0]
        return "file", best, best

    raise KeyError(f"Could not find file or symbol matching '{query}'. Try running `whereami scan` to list available files.")


def find_shortest_path(graph: CodebaseGraph, source_query: str, dest_query: str) -> list[str]:
    """Find shortest directed import path (falling back to undirected) between two files."""
    _, src_file, _ = _match_target(graph, source_query)
    _, dst_file, _ = _match_target(graph, dest_query)
    if src_file == dst_file:
        return [src_file]

    # Directed BFS first
    for undirected in (False, True):
        queue: deque[list[str]] = deque([[src_file]])
        visited = {src_file}
        while queue:
            path = queue.popleft()
            curr = path[-1]
            node = graph.files[curr]
            neighbors = list(node.imports_resolved)
            if undirected:
                neighbors.extend(node.imported_by)
            for nxt in neighbors:
                if nxt == dst_file:
                    return path + [nxt]
                if nxt not in visited:
                    visited.add(nxt)
                    queue.append(path + [nxt])
    return []


def explain_target(
    graph: CodebaseGraph,
    target_query: str,
    *,
    max_depth: int = 4,
    to_query: str | None = None,
) -> ConnectionReport:
    """Explain how a file or symbol connects to the rest of the codebase."""
    kind, file_path, display = _match_target(graph, target_query)
    fnode = graph.files[file_path]

    # Compute transitive blast radius (all files that directly or indirectly import file_path)
    blast: list[str] = []
    visited = {file_path}
    queue: deque[tuple[str, int]] = deque([(file_path, 0)])
    deepest = 0
    while queue:
        curr, depth = queue.popleft()
        if depth >= max_depth:
            continue
        for importer in graph.files[curr].imported_by:
            if importer not in visited:
                visited.add(importer)
                blast.append(importer)
                deepest = max(deepest, depth + 1)
                queue.append((importer, depth + 1))

    # Symbol-level callers and callees
    sym_callers: list[str] = []
    sym_callees: list[str] = []
    target_sym = display.split("::", 1)[1] if "::" in display else None
    for edge in graph.call_edges:
        if target_sym:
            if edge.callee_file == file_path and edge.callee_symbol == target_sym:
                sym_callers.append(f"{edge.caller_file}::{edge.caller_symbol}")
            if edge.caller_file == file_path and edge.caller_symbol == target_sym:
                sym_callees.append(f"{edge.callee_file}::{edge.callee_symbol}")
        else:
            if edge.callee_file == file_path and edge.caller_file != file_path:
                sym_callers.append(f"{edge.caller_file}::{edge.caller_symbol} -> {edge.callee_symbol}")
            if edge.caller_file == file_path and edge.callee_file != file_path:
                sym_callees.append(f"{edge.caller_symbol} -> {edge.callee_file}::{edge.callee_symbol}")

    layer_desc = LAYER_DESCRIPTIONS.get(fnode.layer, "Source module.")
    role_summary = f"{fnode.summary} ({layer_desc})"

    shortest_path: list[str] = []
    shortest_to = ""
    if to_query:
        _, dst_file, _ = _match_target(graph, to_query)
        shortest_to = dst_file
        shortest_path = find_shortest_path(graph, file_path, dst_file)

    return ConnectionReport(
        target=display,
        target_kind=kind,
        file_path=file_path,
        layer=fnode.layer,
        role_summary=role_summary,
        upstream_callers=list(fnode.imported_by),
        downstream_callees=list(fnode.imports_resolved),
        symbol_callers=sorted(set(sym_callers))[:20],
        symbol_callees=sorted(set(sym_callees))[:20],
        blast_radius=sorted(blast),
        blast_depth=deepest,
        shortest_path_to=shortest_to,
        shortest_path=shortest_path,
    )
