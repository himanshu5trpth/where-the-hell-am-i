"""CLI entrypoint for Where the Hell Am I? (`whereami`)."""

from __future__ import annotations

import argparse
import sys
import tempfile
import webbrowser
from pathlib import Path
from typing import Sequence

from . import __app_name__, __version__
from .demo_fixture import materialize_demo_repo
from .graph_engine import build_codebase_graph, explain_target
from .reporters import (
    format_connect_report,
    format_dot,
    format_json_payload,
    format_map_text,
    format_mermaid,
    format_scan_markdown,
    format_scan_text,
    format_tour_markdown,
    format_tour_text,
    format_trace_markdown,
    format_trace_text,
)
from .atlas_html import render_atlas_html
from .scanner import load_config
from .tracer import trace_data_flows
from .tutorial import build_onboarding_tour
from .voice import SCAN_STAGE_MESSAGES


def _log(msg: str, *, verbose: bool, quiet: bool) -> None:
    if verbose and not quiet:
        print(f"[whereami] {msg}", file=sys.stderr)


def _write_or_print(content: str, output_path: str | None, *, dry_run: bool, quiet: bool) -> None:
    if output_path:
        dest = Path(output_path)
        if dry_run:
            if not quiet:
                print(f"[dry-run] Would write {len(content):,} bytes to {dest}")
            return
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(content, encoding="utf-8")
        if not quiet:
            print(f"Wrote {dest.resolve()} ({len(content):,} bytes)")
    else:
        if dry_run:
            if not quiet:
                print(f"[dry-run] Would emit {len(content):,} bytes to stdout")
            return
        print(content)


def _run_interactive_tour(tour) -> int:
    print(f"\n=== {tour.repo_name}: Interactive Onboarding Tour ===")
    print(f"{tour.tagline}\n")
    for ch in tour.chapters:
        print(f"--- Chapter {ch.number}/{len(tour.chapters)}: {ch.title} ---")
        print(f"{ch.subtitle}")
        print(f"\n{ch.narrative}\n")
        if ch.key_files:
            print("Key files:")
            for kf in ch.key_files:
                print(f"  - {kf['path']} [{kf['layer']}] ({kf['loc']} LOC) — {kf['reason']}")
        if ch.tasks:
            print("\nChecklist:")
            for t in ch.tasks:
                print(f"  [ ] {t}")
        try:
            ans = input("\nPress Enter for next chapter (or 'q' to quit): ").strip().lower()
        except EOFError:
            break
        if ans == "q":
            print("Tour paused. Run `whereami tour` anytime to resume.")
            return 0
    if tour.quizzes:
        print("\n=== Quick Comprehension Check ===")
        score = 0
        for q in tour.quizzes:
            print(f"\nQ: {q.prompt}")
            for i, opt in enumerate(q.options, start=1):
                print(f"  {i}. {opt}")
            try:
                raw = input("Your choice (number): ").strip()
            except EOFError:
                break
            if raw.isdigit() and int(raw) - 1 == q.correct_index:
                score += 1
                print(f"Correct! {q.explanation}")
            else:
                print(f"Not quite. Answer: {q.options[q.correct_index]}. {q.explanation}")
        print(f"\nFinal score: {score}/{len(tour.quizzes)}. Welcome to the codebase.")
    return 0


def _cmd_doctor(quiet: bool) -> int:
    py_ver = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
    ok_py = sys.version_info >= (3, 10)
    home = Path.home()
    checks = [
        ("Python >= 3.10", ok_py, py_ver),
        ("Stdlib AST parser", True, "available"),
        ("Antigravity plugin dir", (home / ".gemini" / "config" / "plugins" / "where-the-hell-am-i").exists(), str(home / ".gemini" / "config" / "plugins" / "where-the-hell-am-i")),
        ("Codex skills dir", (home / ".codex" / "skills" / "where-the-hell-am-i").exists(), str(home / ".codex" / "skills" / "where-the-hell-am-i")),
    ]
    if not quiet:
        print(f"{__app_name__} v{__version__} — Doctor Check")
        for label, status, detail in checks:
            mark = "OK  " if status else "INFO"
            print(f"  [{mark}] {label}: {detail}")
        print("\nCore runtime requires zero third-party packages. Ready to map.")
    return 0 if ok_py else 1


def _add_common_flags(p: argparse.ArgumentParser, *, suppress_defaults: bool = False) -> None:
    def _d(val):
        return argparse.SUPPRESS if suppress_defaults else val

    p.add_argument("--config", default=_d(None), help="Path to a JSON config file (default: .whereamirc.json).")
    p.add_argument("--output", "-o", default=_d(None), help="Write output to this file path instead of stdout.")
    p.add_argument(
        "--format",
        "-f",
        choices=["text", "markdown", "json", "html", "mermaid", "dot"],
        default=_d(None),
        help="Output format (command-specific defaults apply if omitted).",
    )
    p.add_argument("--max-files", type=int, default=_d(500), help="Maximum source files to scan (default: 500).")
    p.add_argument("--max-depth", type=int, default=_d(5), help="Max traversal depth for blast radius / traces (default: 5).")
    p.add_argument("--layer", default=_d(None), help="Filter scan to one architectural layer (entrypoint, ui, api, service, data, utility, config, test).")
    p.add_argument("--exclude", action="append", default=_d([]), help="Glob pattern to exclude (repeatable).")
    p.add_argument("--open", action="store_true", dest="open_browser", default=_d(False), help="Open generated HTML Atlas in the default browser.")
    p.add_argument("--verbose", "-v", action="store_true", default=_d(False), help="Print progress messages to stderr.")
    p.add_argument("--quiet", "-q", action="store_true", default=_d(False), help="Suppress non-essential status messages.")
    p.add_argument("--dry-run", action="store_true", default=_d(False), help="Run analysis without writing output files.")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="whereami",
        description=(
            "Where the Hell Am I? — Understand any codebase without reading 500 files. "
            "Generates interactive codebase maps, explains file & function connections, "
            "traces data flows, and builds interactive developer onboarding tutorials."
        ),
    )
    parser.add_argument("--version", action="version", version=f"whereami {__version__} ({__app_name__})")
    _add_common_flags(parser, suppress_defaults=False)

    sub_common = argparse.ArgumentParser(add_help=False)
    _add_common_flags(sub_common, suppress_defaults=True)

    sub = parser.add_subparsers(dest="command", required=True)

    p_demo = sub.add_parser("demo", parents=[sub_common], help="Run a zero-setup demo on the bundled TaskForge full-stack sample repo.")
    p_demo.add_argument("--atlas", help="Optional path to write the demo interactive HTML Atlas.")

    p_scan = sub.add_parser("scan", parents=[sub_common], help="Scan a repository and print an architecture summary, reading order, and hotspots.")
    p_scan.add_argument("path", nargs="?", default=".", help="Path to target repository (default: current directory).")

    p_map = sub.add_parser("map", parents=[sub_common], help="Generate an interactive HTML Atlas (default) or ASCII/Mermaid/DOT/JSON codebase map.")
    p_map.add_argument("path", nargs="?", default=".", help="Path to target repository (default: current directory).")

    p_connect = sub.add_parser("connect", parents=[sub_common], help="Explain how a file or function connects (callers, callees, blast radius, shortest path).")
    p_connect.add_argument("path", help="Path to target repository.")
    p_connect.add_argument("target", help="File path, basename, or symbol name (e.g. routes/tasks.py or create_new_task).")
    p_connect.add_argument("--to", dest="to_target", help="Optional second file/symbol to compute shortest path.")

    p_trace = sub.add_parser("trace", parents=[sub_common], help="Trace how data moves through the application from ingress to sink.")
    p_trace.add_argument("path", nargs="?", default=".", help="Path to target repository (default: current directory).")
    p_trace.add_argument("entry", nargs="?", help="Optional route, file, or function name to trace.")

    p_tour = sub.add_parser("tour", parents=[sub_common], help="Generate an interactive onboarding tutorial for new developers.")
    p_tour.add_argument("path", nargs="?", default=".", help="Path to target repository (default: current directory).")
    p_tour.add_argument("--interactive", "-i", action="store_true", help="Run step-by-step interactive walkthrough in the terminal.")

    sub.add_parser("doctor", parents=[sub_common], help="Check Python runtime and host plugin installation status.")

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "doctor":
        return _cmd_doctor(args.quiet)

    if args.command == "demo":
        with tempfile.TemporaryDirectory(prefix="whereami_demo_") as tmp:
            demo_root = materialize_demo_repo(Path(tmp) / "taskforge-demo")
            _log(SCAN_STAGE_MESSAGES["scan"], verbose=args.verbose, quiet=args.quiet)
            graph = build_codebase_graph(demo_root, max_files=args.max_files)
            _log(SCAN_STAGE_MESSAGES["trace"], verbose=args.verbose, quiet=args.quiet)
            journeys = trace_data_flows(graph, max_depth=args.max_depth)
            _log(SCAN_STAGE_MESSAGES["tour"], verbose=args.verbose, quiet=args.quiet)
            tour = build_onboarding_tour(graph, journeys)

            fmt = args.format or ("html" if args.atlas else "text")
            out_path = args.output or args.atlas
            if fmt == "html":
                html_doc = render_atlas_html(graph, journeys, tour)
                out_path = out_path or "taskforge-atlas.html"
                _write_or_print(html_doc, out_path, dry_run=args.dry_run, quiet=args.quiet)
                if args.open_browser and not args.dry_run:
                    webbrowser.open(Path(out_path).resolve().as_uri())
            elif fmt == "json":
                _write_or_print(format_json_payload(graph, journeys, tour), out_path, dry_run=args.dry_run, quiet=args.quiet)
            elif fmt == "markdown":
                _write_or_print(
                    format_scan_markdown(graph) + "\n\n" + format_trace_markdown(journeys) + "\n\n" + format_tour_markdown(tour),
                    out_path,
                    dry_run=args.dry_run,
                    quiet=args.quiet,
                )
            elif fmt == "mermaid":
                _write_or_print(format_mermaid(graph, journeys), out_path, dry_run=args.dry_run, quiet=args.quiet)
            elif fmt == "dot":
                _write_or_print(format_dot(graph), out_path, dry_run=args.dry_run, quiet=args.quiet)
            else:
                text = (
                    format_scan_text(graph)
                    + "\n"
                    + format_trace_text(journeys)
                    + "\n"
                    + format_tour_text(tour)
                )
                _write_or_print(text, out_path, dry_run=args.dry_run, quiet=args.quiet)
            return 0

    target_root = Path(args.path).resolve()
    cfg = load_config(target_root, args.config)
    max_files = int(cfg.get("max_files", args.max_files))
    max_depth = int(cfg.get("max_depth", args.max_depth))
    excludes = list(cfg.get("exclude", [])) + list(args.exclude or [])
    layer = args.layer or cfg.get("layer")

    try:
        _log(SCAN_STAGE_MESSAGES["scan"], verbose=args.verbose, quiet=args.quiet)
        graph = build_codebase_graph(
            target_root,
            max_files=max_files,
            exclude_patterns=excludes,
            layer_filter=layer,
        )
    except FileNotFoundError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    if args.command == "scan":
        fmt = args.format or "text"
        if fmt == "json":
            content = format_json_payload(graph)
        elif fmt == "markdown":
            content = format_scan_markdown(graph)
        elif fmt == "mermaid":
            content = format_mermaid(graph)
        elif fmt == "dot":
            content = format_dot(graph)
        elif fmt == "html":
            journeys = trace_data_flows(graph, max_depth=max_depth)
            tour = build_onboarding_tour(graph, journeys)
            content = render_atlas_html(graph, journeys, tour)
        else:
            content = format_scan_text(graph)
        _write_or_print(content, args.output, dry_run=args.dry_run, quiet=args.quiet)
        return 0

    if args.command == "map":
        fmt = args.format or "html"
        _log(SCAN_STAGE_MESSAGES["trace"], verbose=args.verbose, quiet=args.quiet)
        journeys = trace_data_flows(graph, max_depth=max_depth)
        _log(SCAN_STAGE_MESSAGES["tour"], verbose=args.verbose, quiet=args.quiet)
        tour = build_onboarding_tour(graph, journeys)

        if fmt == "html":
            _log(SCAN_STAGE_MESSAGES["atlas"], verbose=args.verbose, quiet=args.quiet)
            content = render_atlas_html(graph, journeys, tour)
            out_path = args.output or f"{graph.repo_name}-atlas.html"
            _write_or_print(content, out_path, dry_run=args.dry_run, quiet=args.quiet)
            if args.open_browser and not args.dry_run:
                webbrowser.open(Path(out_path).resolve().as_uri())
        elif fmt == "mermaid":
            _write_or_print(format_mermaid(graph, journeys), args.output, dry_run=args.dry_run, quiet=args.quiet)
        elif fmt == "dot":
            _write_or_print(format_dot(graph), args.output, dry_run=args.dry_run, quiet=args.quiet)
        elif fmt == "json":
            _write_or_print(format_json_payload(graph, journeys, tour), args.output, dry_run=args.dry_run, quiet=args.quiet)
        elif fmt == "markdown":
            _write_or_print(format_scan_markdown(graph) + "\n\n```mermaid\n" + format_mermaid(graph) + "\n```", args.output, dry_run=args.dry_run, quiet=args.quiet)
        else:
            _write_or_print(format_map_text(graph), args.output, dry_run=args.dry_run, quiet=args.quiet)
        return 0

    if args.command == "connect":
        try:
            report = explain_target(graph, args.target, max_depth=max_depth, to_query=args.to_target)
        except KeyError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 2
        fmt = args.format or "text"
        content = format_connect_report(report, fmt=fmt)
        _write_or_print(content, args.output, dry_run=args.dry_run, quiet=args.quiet)
        return 0

    if args.command == "trace":
        _log(SCAN_STAGE_MESSAGES["trace"], verbose=args.verbose, quiet=args.quiet)
        journeys = trace_data_flows(graph, entry_filter=args.entry, max_depth=max_depth)
        fmt = args.format or "text"
        if fmt == "json":
            content = format_json_payload(graph, journeys=journeys)
        elif fmt == "markdown":
            content = format_trace_markdown(journeys)
        elif fmt == "mermaid":
            content = format_mermaid(graph, journeys, sequence_only=True)
        elif fmt == "html":
            tour = build_onboarding_tour(graph, journeys)
            content = render_atlas_html(graph, journeys, tour)
        else:
            content = format_trace_text(journeys)
        _write_or_print(content, args.output, dry_run=args.dry_run, quiet=args.quiet)
        return 0

    if args.command == "tour":
        _log(SCAN_STAGE_MESSAGES["trace"], verbose=args.verbose, quiet=args.quiet)
        journeys = trace_data_flows(graph, max_depth=max_depth)
        _log(SCAN_STAGE_MESSAGES["tour"], verbose=args.verbose, quiet=args.quiet)
        tour = build_onboarding_tour(graph, journeys)
        if args.interactive:
            return _run_interactive_tour(tour)
        fmt = args.format or "markdown"
        if fmt == "html":
            content = render_atlas_html(graph, journeys, tour, default_tab="tutorial")
            out_path = args.output or f"{graph.repo_name}-onboarding.html"
            _write_or_print(content, out_path, dry_run=args.dry_run, quiet=args.quiet)
            if args.open_browser and not args.dry_run:
                webbrowser.open(Path(out_path).resolve().as_uri())
        elif fmt == "json":
            content = format_json_payload(graph, journeys, tour)
            _write_or_print(content, args.output, dry_run=args.dry_run, quiet=args.quiet)
        elif fmt == "text":
            _write_or_print(format_tour_text(tour), args.output, dry_run=args.dry_run, quiet=args.quiet)
        else:
            _write_or_print(format_tour_markdown(tour), args.output, dry_run=args.dry_run, quiet=args.quiet)
        return 0

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
