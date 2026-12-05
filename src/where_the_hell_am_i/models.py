"""Data models for Where the Hell Am I? codebase cartography."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class SymbolInfo:
    name: str
    kind: str  # function, class, method, route, component, cli_command
    file_path: str
    line: int
    end_line: int = 0
    signature: str = ""
    docstring: str = ""
    decorators: list[str] = field(default_factory=list)
    calls: list[str] = field(default_factory=list)
    ingress_kind: str = ""  # http_route, cli_entry, ui_handler, event_listener, main
    ingress_detail: str = ""  # e.g., "POST /api/tasks"
    sink_kinds: list[str] = field(default_factory=list)  # db_write, db_read, http_out, file_io, ui_render, response
    sink_details: list[str] = field(default_factory=list)

    @property
    def qualified_id(self) -> str:
        return f"{self.file_path}::{self.name}"

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["qualified_id"] = self.qualified_id
        return data


@dataclass
class ImportEdge:
    source: str
    target: str
    raw_import: str
    line: int = 1
    kind: str = "import"  # import, dynamic_import, reexport

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class CallEdge:
    caller_file: str
    caller_symbol: str
    callee_file: str
    callee_symbol: str
    line: int = 1

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class FileNode:
    path: str  # POSIX relative path
    language: str
    layer: str  # entrypoint, api, ui, service, data, config, utility, test
    loc: int
    size_bytes: int
    summary: str = ""
    imports_raw: list[str] = field(default_factory=list)
    imports_resolved: list[str] = field(default_factory=list)
    imported_by: list[str] = field(default_factory=list)
    symbols: list[SymbolInfo] = field(default_factory=list)
    fan_in: int = 0
    fan_out: int = 0
    centrality: float = 0.0
    is_entrypoint: bool = False
    is_orphan: bool = False
    has_db_sink: bool = False
    has_http_ingress: bool = False
    excerpt: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "path": self.path,
            "language": self.language,
            "layer": self.layer,
            "loc": self.loc,
            "size_bytes": self.size_bytes,
            "summary": self.summary,
            "imports_raw": self.imports_raw,
            "imports_resolved": self.imports_resolved,
            "imported_by": self.imported_by,
            "symbols": [s.to_dict() for s in self.symbols],
            "fan_in": self.fan_in,
            "fan_out": self.fan_out,
            "centrality": round(self.centrality, 4),
            "is_entrypoint": self.is_entrypoint,
            "is_orphan": self.is_orphan,
            "has_db_sink": self.has_db_sink,
            "has_http_ingress": self.has_http_ingress,
            "excerpt": self.excerpt,
        }


@dataclass
class CodebaseGraph:
    root: str
    repo_name: str
    files: dict[str, FileNode] = field(default_factory=dict)
    import_edges: list[ImportEdge] = field(default_factory=list)
    call_edges: list[CallEdge] = field(default_factory=list)
    cycles: list[list[str]] = field(default_factory=list)
    orphans: list[str] = field(default_factory=list)
    entrypoints: list[str] = field(default_factory=list)
    reading_order: list[str] = field(default_factory=list)
    hotspots: list[str] = field(default_factory=list)
    language_counts: dict[str, int] = field(default_factory=dict)
    layer_counts: dict[str, int] = field(default_factory=dict)
    total_loc: int = 0
    health_score: int = 100
    health_verdict: str = "Clean Cartography"
    skipped_files: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "root": self.root,
            "repo_name": self.repo_name,
            "total_files": len(self.files),
            "total_loc": self.total_loc,
            "skipped_files": self.skipped_files,
            "language_counts": self.language_counts,
            "layer_counts": self.layer_counts,
            "health_score": self.health_score,
            "health_verdict": self.health_verdict,
            "entrypoints": self.entrypoints,
            "reading_order": self.reading_order,
            "hotspots": self.hotspots,
            "cycles": self.cycles,
            "orphans": self.orphans,
            "files": {k: v.to_dict() for k, v in self.files.items()},
            "import_edges": [e.to_dict() for e in self.import_edges],
            "call_edges": [e.to_dict() for e in self.call_edges],
        }


@dataclass
class ConnectionReport:
    target: str
    target_kind: str  # file or symbol
    file_path: str
    layer: str
    role_summary: str
    upstream_callers: list[str] = field(default_factory=list)
    downstream_callees: list[str] = field(default_factory=list)
    symbol_callers: list[str] = field(default_factory=list)
    symbol_callees: list[str] = field(default_factory=list)
    blast_radius: list[str] = field(default_factory=list)
    blast_depth: int = 0
    shortest_path_to: str = ""
    shortest_path: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class DataFlowHop:
    step: int
    file_path: str
    symbol: str
    line: int
    layer: str
    role: str  # ingress, transform, handoff, sink
    detail: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class DataFlowJourney:
    journey_id: str
    title: str
    trigger: str
    sink_summary: str
    hops: list[DataFlowHop] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "journey_id": self.journey_id,
            "title": self.title,
            "trigger": self.trigger,
            "sink_summary": self.sink_summary,
            "hops": [h.to_dict() for h in self.hops],
        }


@dataclass
class QuizQuestion:
    question_id: str
    prompt: str
    options: list[str]
    correct_index: int
    explanation: str
    related_file: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class TutorialChapter:
    chapter_id: str
    number: int
    title: str
    subtitle: str
    narrative: str
    key_files: list[dict[str, Any]] = field(default_factory=list)
    tasks: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class OnboardingTour:
    repo_name: str
    tagline: str
    estimated_minutes: int
    chapters: list[TutorialChapter] = field(default_factory=list)
    quizzes: list[QuizQuestion] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "repo_name": self.repo_name,
            "tagline": self.tagline,
            "estimated_minutes": self.estimated_minutes,
            "chapters": [c.to_dict() for c in self.chapters],
            "quizzes": [q.to_dict() for q in self.quizzes],
        }
