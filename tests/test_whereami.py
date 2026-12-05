"""Comprehensive unit tests for Where the Hell Am I? (`whereami`)."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from io import StringIO
from pathlib import Path
from unittest.mock import patch

ROOT_SRC = Path(__file__).resolve().parent.parent / "src"
if str(ROOT_SRC) not in sys.path:
    sys.path.insert(0, str(ROOT_SRC))

from where_the_hell_am_i.atlas_html import render_atlas_html
from where_the_hell_am_i.cli import main as cli_main
from where_the_hell_am_i.demo_fixture import materialize_demo_repo
from where_the_hell_am_i.graph_engine import build_codebase_graph, explain_target, find_shortest_path
from where_the_hell_am_i.reporters import format_dot, format_mermaid
from where_the_hell_am_i.tracer import trace_data_flows
from where_the_hell_am_i.tutorial import build_onboarding_tour


class TestWhereAmICore(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="whereami_test_")
        self.repo = materialize_demo_repo(Path(self._tmp.name) / "taskforge-demo")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_graph_layers_imports_calls_and_orphans(self) -> None:
        graph = build_codebase_graph(self.repo)
        self.assertGreaterEqual(len(graph.files), 9)
        self.assertIn("backend/main.py", graph.files)
        self.assertEqual(graph.files["backend/main.py"].layer, "entrypoint")
        self.assertEqual(graph.files["backend/routes/tasks.py"].layer, "api")
        self.assertEqual(graph.files["backend/services/task_service.py"].layer, "service")
        self.assertEqual(graph.files["backend/data/task_store.py"].layer, "data")
        self.assertEqual(graph.files["frontend/components/TaskBoard.tsx"].layer, "ui")
        self.assertEqual(graph.files["tests/test_tasks.py"].layer, "test")

        # Verify resolved imports and calls
        self.assertIn("backend/routes/tasks.py", graph.files["backend/main.py"].imports_resolved)
        self.assertIn("backend/data/task_store.py", graph.files["backend/services/task_service.py"].imports_resolved)
        self.assertIn("frontend/api/client.ts", graph.files["frontend/components/TaskBoard.tsx"].imports_resolved)
        self.assertGreater(len(graph.call_edges), 0)

        # Legacy exporter is an orphan
        self.assertIn("backend/utils/legacy_exporter.py", graph.orphans)
        self.assertEqual(graph.cycles, [])
        self.assertGreaterEqual(graph.health_score, 80)

    def test_cycle_detection(self) -> None:
        (self.repo / "backend/a.py").write_text("import backend.b\ndef fa(): return 1\n", encoding="utf-8")
        (self.repo / "backend/b.py").write_text("import backend.a\ndef fb(): return 2\n", encoding="utf-8")
        graph = build_codebase_graph(self.repo)
        self.assertTrue(any("backend/a.py" in cyc and "backend/b.py" in cyc for cyc in graph.cycles))

    def test_connect_blast_radius_and_shortest_path(self) -> None:
        graph = build_codebase_graph(self.repo)
        report = explain_target(graph, "backend/utils/validators.py", to_query="backend/main.py")
        self.assertEqual(report.file_path, "backend/utils/validators.py")
        self.assertIn("backend/routes/tasks.py", report.upstream_callers)
        self.assertIn("backend/services/task_service.py", report.upstream_callers)
        self.assertIn("backend/main.py", report.blast_radius)
        self.assertGreaterEqual(len(report.shortest_path), 2)

        path = find_shortest_path(graph, "backend/main.py", "backend/data/task_store.py")
        self.assertEqual(path[0], "backend/main.py")
        self.assertEqual(path[-1], "backend/data/task_store.py")

    def test_data_flow_tracer(self) -> None:
        graph = build_codebase_graph(self.repo)
        journeys = trace_data_flows(graph)
        self.assertGreaterEqual(len(journeys), 2)
        post_flows = [j for j in journeys if "POST /api/tasks" in j.trigger]
        self.assertEqual(len(post_flows), 1)
        hops = post_flows[0].hops
        self.assertGreaterEqual(len(hops), 3)
        self.assertEqual(hops[0].role, "ingress")
        self.assertEqual(hops[-1].file_path, "backend/data/task_store.py")

    def test_onboarding_tutorial_and_html_atlas(self) -> None:
        graph = build_codebase_graph(self.repo)
        journeys = trace_data_flows(graph)
        tour = build_onboarding_tour(graph, journeys)
        self.assertEqual(len(tour.chapters), 5)
        self.assertGreaterEqual(len(tour.quizzes), 2)

        html_doc = render_atlas_html(graph, journeys, tour)
        self.assertIn("<!DOCTYPE html>", html_doc)
        self.assertIn("whereami-data", html_doc)
        self.assertIn("backend/routes/tasks.py", html_doc)
        # Ensure zero external CDN scripts
        self.assertNotIn("https://cdn.", html_doc)

    def test_mermaid_and_dot_formats(self) -> None:
        graph = build_codebase_graph(self.repo)
        journeys = trace_data_flows(graph)
        mmd = format_mermaid(graph, journeys)
        self.assertIn("flowchart LR", mmd)
        seq = format_mermaid(graph, journeys, sequence_only=True)
        self.assertIn("sequenceDiagram", seq)
        dot = format_dot(graph)
        self.assertIn("digraph", dot)


class TestWhereAmICLI(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="whereami_cli_")
        self.repo = materialize_demo_repo(Path(self._tmp.name) / "taskforge-demo")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _run_cli(self, argv: list[str]) -> tuple[int, str]:
        buf = StringIO()
        with patch("sys.stdout", buf):
            code = cli_main(argv)
        return code, buf.getvalue()

    def test_cli_demo_scan_connect_trace_tour_doctor(self) -> None:
        code, out = self._run_cli(["demo", "--dry-run"])
        self.assertEqual(code, 0)
        self.assertIn("dry-run", out)

        code, out = self._run_cli(["--format", "json", "scan", str(self.repo)])
        self.assertEqual(code, 0)
        parsed = json.loads(out)
        self.assertIn("graph", parsed)

        code, out = self._run_cli(["connect", str(self.repo), "validators.py", "--to", "main.py"])
        self.assertEqual(code, 0)
        self.assertIn("Blast", out)
        self.assertIn("Shortest path", out)

        code, out = self._run_cli(["--format", "mermaid", "trace", str(self.repo), "create_task"])
        self.assertEqual(code, 0)
        self.assertIn("sequenceDiagram", out)

        out_html = Path(self._tmp.name) / "atlas.html"
        code, _ = self._run_cli(["--format", "html", "--output", str(out_html), "map", str(self.repo)])
        self.assertEqual(code, 0)
        self.assertTrue(out_html.is_file())
        self.assertIn("Where the Hell Am I?", out_html.read_text(encoding="utf-8"))

        out_md = Path(self._tmp.name) / "ONBOARDING.md"
        code, _ = self._run_cli(["--format", "markdown", "--output", str(out_md), "tour", str(self.repo)])
        self.assertEqual(code, 0)
        self.assertTrue(out_md.is_file())
        self.assertIn("Chapter 1", out_md.read_text(encoding="utf-8"))

        code, out = self._run_cli(["doctor"])
        self.assertEqual(code, 0)
        self.assertIn("Ready to map", out)


if __name__ == "__main__":
    unittest.main()
