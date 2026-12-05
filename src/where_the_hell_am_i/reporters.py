"""Text, Markdown, Mermaid, Graphviz DOT, and JSON reporters for Where the Hell Am I?"""

from __future__ import annotations

import json
import re
from typing import Any

from .models import CodebaseGraph, ConnectionReport, DataFlowJourney, OnboardingTour
from .scanner import LAYER_ORDER
from .voice import BANNER_QUIPS, blast_radius_quip, cycle_quip, orphan_quip, pick_verdict


def _safe_id(text: str) -> str:
    return "n_" + re.sub(r"[^A-Za-z0-9_]", "_", text)


def format_json_payload(
    graph: CodebaseGraph,
    journeys: list[DataFlowJourney] | None = None,
    tour: OnboardingTour | None = None,
) -> str:
    payload: dict[str, Any] = {"graph": graph.to_dict()}
    if journeys is not None:
        payload["data_flows"] = [j.to_dict() for j in journeys]
    if tour is not None:
        payload["tutorial"] = tour.to_dict()
    return json.dumps(payload, indent=2)


def format_scan_text(graph: CodebaseGraph) -> str:
    verdict_title, verdict_quip = pick_verdict(graph.health_score)
    lines: list[str] = [
        f"=== Where the Hell Am I? :: {graph.repo_name} ===",
        BANNER_QUIPS[len(graph.files) % len(BANNER_QUIPS)],
        "",
        f"Files mapped : {len(graph.files)} ({graph.total_loc:,} LOC, {graph.skipped_files} skipped)",
        f"Connections  : {len(graph.import_edges)} file imports | {len(graph.call_edges)} function calls",
        f"Health score : {graph.health_score}/100 — {verdict_title}",
        f"Diagnosis    : {verdict_quip}",
        "",
        "Languages    : " + (", ".join(f"{k} ({v})" for k, v in graph.language_counts.items()) or "none"),
        "Layers       : " + (", ".join(f"{k} ({v})" for k, v in graph.layer_counts.items()) or "none"),
        "",
        "Start Reading Here (Top Entrypoints & Hubs):",
    ]
    for idx, p in enumerate(graph.reading_order, start=1):
        node = graph.files[p]
        lines.append(f"  {idx}. {p} [{node.layer}] (fan-in:{node.fan_in}, fan-out:{node.fan_out}) — {node.summary}")

    if graph.hotspots:
        lines.append("")
        lines.append("Load-Bearing Hotspots (Touch Carefully):")
        for p in graph.hotspots[:5]:
            node = graph.files[p]
            lines.append(f"  * {p} — imported by {node.fan_in} file(s), centrality {node.centrality:.2f}")

    lines.append("")
    lines.append(f"Circular Imports : {cycle_quip(len(graph.cycles))}")
    for cyc in graph.cycles[:4]:
        lines.append("  - " + " <-> ".join(cyc))

    lines.append(f"Orphan Files     : {orphan_quip(len(graph.orphans))}")
    for orph in graph.orphans[:5]:
        lines.append(f"  - {orph}")

    lines.append("")
    lines.append("Next moves:")
    lines.append(f"  whereami map {graph.root} --open")
    lines.append(f"  whereami trace {graph.root}")
    lines.append(f"  whereami tour {graph.root} --interactive")
    return "\n".join(lines)


def format_scan_markdown(graph: CodebaseGraph) -> str:
    verdict_title, verdict_quip = pick_verdict(graph.health_score)
    lines = [
        f"# Codebase Map: `{graph.repo_name}`",
        "",
        f"> **{graph.health_score}/100 ({verdict_title})** — {verdict_quip}",
        "",
        f"- **Mapped files**: {len(graph.files)} ({graph.total_loc:,} LOC)",
        f"- **Import edges**: {len(graph.import_edges)} | **Call edges**: {len(graph.call_edges)}",
        f"- **Languages**: {', '.join(f'`{k}` ({v})' for k, v in graph.language_counts.items())}",
        f"- **Layers**: {', '.join(f'`{k}` ({v})' for k, v in graph.layer_counts.items())}",
        "",
        "## Start Reading Here",
        "",
        "| Order | File | Layer | Fan-In | Fan-Out | Role |",
        "| ---: | --- | --- | ---: | ---: | --- |",
    ]
    for idx, p in enumerate(graph.reading_order, start=1):
        n = graph.files[p]
        lines.append(f"| {idx} | `{p}` | `{n.layer}` | {n.fan_in} | {n.fan_out} | {n.summary} |")

    if graph.cycles:
        lines.extend(["", "## Circular Dependencies", ""])
        for cyc in graph.cycles:
            lines.append("- " + " <-> ".join(f"`{c}`" for c in cyc))

    if graph.orphans:
        lines.extend(["", "## Orphan Files", ""])
        for orph in graph.orphans[:15]:
            lines.append(f"- `{orph}`")

    return "\n".join(lines)


def format_map_text(graph: CodebaseGraph) -> str:
    lines = [f"=== ASCII Architecture Map :: {graph.repo_name} ===", ""]
    by_layer: dict[str, list[str]] = {layer: [] for layer in LAYER_ORDER}
    for p, node in sorted(graph.files.items()):
        by_layer.setdefault(node.layer, []).append(p)

    for layer in LAYER_ORDER:
        items = by_layer.get(layer, [])
        if not items:
            continue
        lines.append(f"[{layer.upper()}] ({len(items)} file(s))")
        for p in items:
            node = graph.files[p]
            targets = ", ".join(node.imports_resolved[:4])
            if len(node.imports_resolved) > 4:
                targets += f" (+{len(node.imports_resolved) - 4} more)"
            arrow = f"  -->  {targets}" if targets else "  (leaf)"
            lines.append(f"  ├─ {p} (in:{node.fan_in}/out:{node.fan_out}){arrow}")
        lines.append("")
    return "\n".join(lines)


def format_connect_report(report: ConnectionReport, *, fmt: str = "text") -> str:
    if fmt == "json":
        return json.dumps(report.to_dict(), indent=2)

    if fmt == "markdown":
        lines = [
            f"# Connection Explorer: `{report.target}`",
            "",
            f"- **Kind**: `{report.target_kind}` | **Layer**: `{report.layer}` | **File**: `{report.file_path}`",
            f"- **Role**: {report.role_summary}",
            f"- **Blast radius**: {len(report.blast_radius)} file(s) (depth {report.blast_depth}) — {blast_radius_quip(len(report.blast_radius))}",
            "",
            "## Upstream Callers / Importers",
            *( [f"- `{u}`" for u in report.upstream_callers] or ["- None (entrypoint or leaf)"] ),
            "",
            "## Downstream Dependencies",
            *( [f"- `{d}`" for d in report.downstream_callees] or ["- None (zero internal imports)"] ),
        ]
        if report.symbol_callers:
            lines.extend(["", "## Function Callers", *[f"- `{s}`" for s in report.symbol_callers]])
        if report.symbol_callees:
            lines.extend(["", "## Function Callees", *[f"- `{s}`" for s in report.symbol_callees]])
        if report.shortest_path_to:
            lines.extend(["", f"## Shortest Path to `{report.shortest_path_to}`"])
            if report.shortest_path:
                lines.append(" -> ".join(f"`{p}`" for p in report.shortest_path))
            else:
                lines.append("No import path found between these two targets.")
        return "\n".join(lines)

    lines = [
        f"=== Connection Explorer :: {report.target} ===",
        f"File  : {report.file_path} [{report.layer}]",
        f"Role  : {report.role_summary}",
        f"Blast : {blast_radius_quip(len(report.blast_radius))}",
        "",
        "Who imports this (Upstream):",
        *( [f"  <- {u}" for u in report.upstream_callers] or ["  (none — front door or standalone file)"] ),
        "",
        "What this imports (Downstream):",
        *( [f"  -> {d}" for d in report.downstream_callees] or ["  (none — leaf module)"] ),
    ]
    if report.symbol_callers:
        lines.extend(["", "Function-level callers:", *[f"  <- {s}" for s in report.symbol_callers[:10]]])
    if report.symbol_callees:
        lines.extend(["", "Function-level callees:", *[f"  -> {s}" for s in report.symbol_callees[:10]]])
    if report.blast_radius:
        lines.extend(["", f"Transitive blast radius ({len(report.blast_radius)} file(s)):"])
        for b in report.blast_radius[:15]:
            lines.append(f"  ! {b}")
    if report.shortest_path_to:
        lines.append("")
        lines.append(f"Shortest path to {report.shortest_path_to}:")
        if report.shortest_path:
            lines.append("  " + "  ==>  ".join(report.shortest_path))
        else:
            lines.append("  No connection path found.")
    return "\n".join(lines)


def format_trace_text(journeys: list[DataFlowJourney]) -> str:
    if not journeys:
        return "No data flow journeys matched. Try `whereami trace <repo> <symbol_name>`."
    lines = ["=== Data Flow Journeys (Ingress -> Handoffs -> Sink) ===", ""]
    for j in journeys:
        lines.append(f"[{j.journey_id}] {j.title}")
        lines.append(f"  Trigger : {j.trigger}")
        lines.append(f"  Sink    : {j.sink_summary}")
        for hop in j.hops:
            lines.append(
                f"    {hop.step}. [{hop.role.upper():8s}] {hop.file_path}:{hop.line} :: {hop.symbol}() — {hop.detail}"
            )
        lines.append("")
    return "\n".join(lines)


def format_trace_markdown(journeys: list[DataFlowJourney]) -> str:
    if not journeys:
        return "## Data Flow Journeys\n\nNo journeys matched."
    lines = ["## Data Flow Journeys", ""]
    for j in journeys:
        lines.extend([
            f"### {j.title}",
            f"- **Trigger**: `{j.trigger}`",
            f"- **Sink**: {j.sink_summary}",
            "",
            "| Step | Role | Location | Symbol | Detail |",
            "| ---: | --- | --- | --- | --- |",
        ])
        for hop in j.hops:
            lines.append(f"| {hop.step} | `{hop.role}` | `{hop.file_path}:{hop.line}` | `{hop.symbol}` | {hop.detail} |")
        lines.append("")
    return "\n".join(lines)


def format_tour_text(tour: OnboardingTour) -> str:
    lines = [
        f"=== New-Developer Onboarding Tour :: {tour.repo_name} ===",
        f"{tour.tagline} (~{tour.estimated_minutes} min)",
        "",
    ]
    for ch in tour.chapters:
        lines.append(f"Chapter {ch.number}: {ch.title}")
        lines.append(f"  {ch.subtitle}")
        lines.append(f"  {ch.narrative}")
        for kf in ch.key_files:
            lines.append(f"    * {kf['path']} [{kf['layer']}] — {kf['reason']}")
        for task in ch.tasks:
            lines.append(f"    [ ] {task}")
        lines.append("")
    if tour.quizzes:
        lines.append(f"Comprehension Checks ({len(tour.quizzes)} questions ready in HTML Atlas or `--interactive` mode).")
    return "\n".join(lines)


def format_tour_markdown(tour: OnboardingTour) -> str:
    lines = [
        f"# Onboarding Guide: `{tour.repo_name}`",
        "",
        f"*{tour.tagline}* (Estimated reading time: **{tour.estimated_minutes} minutes**)",
        "",
    ]
    for ch in tour.chapters:
        lines.extend([
            f"## Chapter {ch.number}: {ch.title}",
            f"*{ch.subtitle}*",
            "",
            ch.narrative,
            "",
        ])
        if ch.key_files:
            lines.extend([
                "| File | Layer | LOC | Why read it |",
                "| --- | --- | ---: | --- |",
            ])
            for kf in ch.key_files:
                lines.append(f"| `{kf['path']}` | `{kf['layer']}` | {kf['loc']} | {kf['reason']} |")
            lines.append("")
        if ch.tasks:
            lines.append("**Checklist:**")
            for task in ch.tasks:
                lines.append(f"- [ ] {task}")
            lines.append("")

    if tour.quizzes:
        lines.extend(["## Self-Check Questions", ""])
        for idx, q in enumerate(tour.quizzes, start=1):
            lines.append(f"{idx}. **{q.prompt}**")
            for opt in q.options:
                lines.append(f"   - `{opt}`")
            lines.append(f"   <details><summary>Reveal answer</summary><strong>{q.options[q.correct_index]}</strong> — {q.explanation}</details>")
            lines.append("")
    return "\n".join(lines)


def format_mermaid(
    graph: CodebaseGraph,
    journeys: list[DataFlowJourney] | None = None,
    *,
    sequence_only: bool = False,
) -> str:
    if sequence_only and journeys:
        j = journeys[0]
        lines = ["sequenceDiagram"]
        for idx in range(len(j.hops) - 1):
            a = j.hops[idx]
            b = j.hops[idx + 1]
            lines.append(f"    participant {_safe_id(a.file_path)} as {a.file_path}")
            lines.append(f"    participant {_safe_id(b.file_path)} as {b.file_path}")
            lines.append(f"    {_safe_id(a.file_path)}->>{_safe_id(b.file_path)}: {b.symbol}() ({b.role})")
        if len(j.hops) == 1:
            a = j.hops[0]
            lines.append(f"    participant {_safe_id(a.file_path)} as {a.file_path}")
            lines.append(f"    Note over {_safe_id(a.file_path)}: {a.symbol}() — {a.detail}")
        return "\n".join(lines)

    lines = ["flowchart LR"]
    by_layer: dict[str, list[str]] = {}
    for p, node in sorted(graph.files.items()):
        by_layer.setdefault(node.layer, []).append(p)

    for layer in LAYER_ORDER:
        items = by_layer.get(layer, [])
        if not items:
            continue
        lines.append(f'    subgraph layer_{layer}["{layer.upper()}"]')
        for p in items[:30]:
            lines.append(f'        {_safe_id(p)}["{p}"]')
        lines.append("    end")

    for edge in graph.import_edges[:120]:
        lines.append(f"    {_safe_id(edge.source)} --> {_safe_id(edge.target)}")
    return "\n".join(lines)


def format_dot(graph: CodebaseGraph) -> str:
    lines = [
        f'digraph "{graph.repo_name}" {{',
        '  rankdir=LR;',
        '  node [shape=box, style="rounded,filled", fontname="Helvetica"];',
    ]
    colors = {
        "entrypoint": "#fde68a",
        "ui": "#bfdbfe",
        "api": "#c7d2fe",
        "service": "#bbf7d0",
        "data": "#fecaca",
        "utility": "#e5e7eb",
        "config": "#f3e8ff",
        "test": "#fed7aa",
    }
    for p, node in sorted(graph.files.items()):
        fill = colors.get(node.layer, "#ffffff")
        lines.append(f'  "{p}" [fillcolor="{fill}", label="{p}\\n[{node.layer} | {node.loc} LOC]"];')
    for edge in graph.import_edges:
        lines.append(f'  "{edge.source}" -> "{edge.target}";')
    lines.append("}")
    return "\n".join(lines)
