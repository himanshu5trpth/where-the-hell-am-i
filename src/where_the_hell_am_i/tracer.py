"""End-to-end data flow tracer: ingress -> transforms/handoffs -> sinks."""

from __future__ import annotations

from collections import defaultdict

from .models import CodebaseGraph, DataFlowHop, DataFlowJourney, SymbolInfo


def _describe_sink(sym: SymbolInfo) -> str:
    if not sym.sink_kinds:
        return "Returns response / result"
    labels = {
        "db_write": "Database/file write",
        "db_read": "Database/file read",
        "http_out": "Outgoing HTTP request",
        "ui_render": "UI render",
    }
    return ", ".join(labels.get(k, k) for k in sym.sink_kinds)


def trace_data_flows(
    graph: CodebaseGraph,
    *,
    entry_filter: str | None = None,
    max_journeys: int = 8,
    max_depth: int = 6,
) -> list[DataFlowJourney]:
    """Discover and trace end-to-end data journeys from ingress points to sinks."""
    # Map (file, symbol) -> list of downstream (file, symbol)
    call_adj: dict[tuple[str, str], list[tuple[str, str]]] = defaultdict(list)
    for edge in graph.call_edges:
        call_adj[(edge.caller_file, edge.caller_symbol)].append((edge.callee_file, edge.callee_symbol))

    # Map (file, symbol) -> SymbolInfo
    sym_map: dict[tuple[str, str], SymbolInfo] = {}
    ingress_candidates: list[SymbolInfo] = []
    for rel, fnode in graph.files.items():
        if fnode.layer == "test":
            continue
        for sym in fnode.symbols:
            sym_map[(rel, sym.name)] = sym
            if sym.ingress_kind:
                ingress_candidates.append(sym)

    # Fallback: if no explicit route/CLI/UI decorators, pick top functions in entrypoints/api/ui
    if not ingress_candidates:
        for rel in graph.entrypoints + graph.reading_order:
            fnode = graph.files.get(rel)
            if not fnode or fnode.layer == "test":
                continue
            for sym in fnode.symbols:
                if sym.kind in {"function", "route", "component", "method"}:
                    ingress_candidates.append(sym)
                    break

    if entry_filter:
        needle = entry_filter.lower().strip()
        filtered = [
            s
            for s in ingress_candidates
            if needle in s.name.lower()
            or needle in s.file_path.lower()
            or needle in s.ingress_detail.lower()
        ]
        # Also allow filtering by ANY symbol in the codebase if user passed a specific function
        if not filtered:
            for (_, _), sym in sym_map.items():
                if needle in sym.name.lower() or needle in sym.file_path.lower():
                    filtered.append(sym)
        ingress_candidates = filtered

    # Prioritize HTTP routes, then CLI entries, then UI handlers
    priority = {"http_route": 0, "cli_entry": 1, "ui_handler": 2, "": 3}
    ingress_candidates.sort(key=lambda s: (priority.get(s.ingress_kind, 3), s.file_path, s.line))

    journeys: list[DataFlowJourney] = []
    seen_titles: set[str] = set()

    for idx, entry in enumerate(ingress_candidates, start=1):
        trigger = entry.ingress_detail or f"{entry.file_path}::{entry.name}"
        title = f"{trigger} ({entry.name})"
        if title in seen_titles:
            continue
        seen_titles.add(title)

        hops: list[DataFlowHop] = []
        visited_syms: set[tuple[str, str]] = {(entry.file_path, entry.name)}
        visited_files: set[str] = {entry.file_path}

        entry_layer = graph.files[entry.file_path].layer
        hops.append(
            DataFlowHop(
                step=1,
                file_path=entry.file_path,
                symbol=entry.name,
                line=entry.line,
                layer=entry_layer,
                role="ingress",
                detail=f"Receives input via {trigger}",
            )
        )

        # Walk symbol call graph greedily (preferring cross-file and sink-bearing callees)
        curr_key = (entry.file_path, entry.name)
        sink_summary = _describe_sink(entry) if entry.sink_kinds else "Returns response / output"

        for _ in range(max_depth - 1):
            next_syms = [k for k in call_adj.get(curr_key, []) if k not in visited_syms]
            if next_syms:
                # Score next hops: prefer data/service layers and sinks
                def _hop_score(k: tuple[str, str]) -> tuple[int, int, int]:
                    s_obj = sym_map.get(k)
                    has_sink = 1 if (s_obj and s_obj.sink_kinds) else 0
                    diff_file = 1 if k[0] != curr_key[0] else 0
                    deg = len(call_adj.get(k, []))
                    return (diff_file, has_sink, deg)

                next_syms.sort(key=_hop_score, reverse=True)
                nxt = next_syms[0]
                visited_syms.add(nxt)
                visited_files.add(nxt[0])
                s_obj = sym_map.get(nxt)
                nxt_layer = graph.files[nxt[0]].layer if nxt[0] in graph.files else "service"
                is_sink = bool(s_obj and s_obj.sink_kinds)
                role = "sink" if is_sink else ("handoff" if nxt[0] != curr_key[0] else "transform")
                detail = _describe_sink(s_obj) if is_sink and s_obj else f"Processes data in {nxt[1]}()"
                hops.append(
                    DataFlowHop(
                        step=len(hops) + 1,
                        file_path=nxt[0],
                        symbol=nxt[1],
                        line=s_obj.line if s_obj else 1,
                        layer=nxt_layer,
                        role=role,
                        detail=detail,
                    )
                )
                if is_sink and s_obj:
                    sink_summary = _describe_sink(s_obj)
                    if nxt_layer == "data":
                        break
                curr_key = nxt
            else:
                # Fallback to file-level import hop when call-level edge wasn't resolved
                curr_file = curr_key[0]
                fnode = graph.files.get(curr_file)
                if not fnode:
                    break
                next_files = [
                    imp
                    for imp in fnode.imports_resolved
                    if imp not in visited_files and graph.files[imp].layer not in {"test", "config"}
                ]
                if not next_files:
                    break
                # Prefer service -> data progression
                layer_rank = {"service": 0, "data": 1, "api": 2, "utility": 3, "ui": 4, "entrypoint": 5}
                next_files.sort(key=lambda p: (layer_rank.get(graph.files[p].layer, 9), -graph.files[p].fan_in))
                nf = next_files[0]
                visited_files.add(nf)
                nf_node = graph.files[nf]
                rep_sym = nf_node.symbols[0] if nf_node.symbols else None
                sym_name = rep_sym.name if rep_sym else "(module)"
                is_sink = nf_node.has_db_sink or bool(rep_sym and rep_sym.sink_kinds)
                role = "sink" if is_sink else "handoff"
                detail = _describe_sink(rep_sym) if (is_sink and rep_sym) else (
                    "Reads/writes persistent data" if nf_node.has_db_sink else f"Delegates to {nf_node.layer} module"
                )
                hops.append(
                    DataFlowHop(
                        step=len(hops) + 1,
                        file_path=nf,
                        symbol=sym_name,
                        line=rep_sym.line if rep_sym else 1,
                        layer=nf_node.layer,
                        role=role,
                        detail=detail,
                    )
                )
                if is_sink:
                    sink_summary = detail
                    if nf_node.layer == "data":
                        break
                curr_key = (nf, sym_name)

        journeys.append(
            DataFlowJourney(
                journey_id=f"flow-{idx}",
                title=title,
                trigger=trigger,
                sink_summary=sink_summary,
                hops=hops,
            )
        )
        if len(journeys) >= max_journeys:
            break

    return journeys
