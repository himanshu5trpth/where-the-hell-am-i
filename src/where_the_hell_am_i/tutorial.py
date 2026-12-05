"""Interactive New-Developer Onboarding Tutorial generator."""

from __future__ import annotations

from .models import CodebaseGraph, DataFlowJourney, OnboardingTour, QuizQuestion, TutorialChapter
from .scanner import LAYER_DESCRIPTIONS
from .voice import blast_radius_quip


def build_onboarding_tour(
    graph: CodebaseGraph,
    journeys: list[DataFlowJourney],
) -> OnboardingTour:
    """Create a 5-chapter interactive onboarding quest tailored to the scanned codebase."""
    top_langs = ", ".join(f"{lang} ({cnt})" for lang, cnt in list(graph.language_counts.items())[:4]) or "source files"
    top_layers = ", ".join(f"{layer} ({cnt})" for layer, cnt in list(graph.layer_counts.items())[:5])

    def _file_card(path: str, reason: str) -> dict[str, object]:
        node = graph.files[path]
        return {
            "path": path,
            "layer": node.layer,
            "loc": node.loc,
            "fan_in": node.fan_in,
            "fan_out": node.fan_out,
            "summary": node.summary,
            "reason": reason,
            "excerpt": node.excerpt,
        }

    # Chapter 1: 60-Second Orientation
    ch1_files = [
        _file_card(p, "Recommended starter file")
        for p in graph.reading_order[:3]
        if p in graph.files
    ]
    ch1 = TutorialChapter(
        chapter_id="ch-orientation",
        number=1,
        title="You Are Here (60-Second Orientation)",
        subtitle="Skip the 500-file guilt trip. Start with the big picture.",
        narrative=(
            f"{graph.repo_name} contains {len(graph.files)} mapped source files ({graph.total_loc:,} lines) "
            f"across {top_langs}. Architectural zones: {top_layers}. "
            f"Cartography score: {graph.health_score}/100 ({graph.health_verdict})."
        ),
        key_files=ch1_files,
        tasks=[
            "Skim the layer counts and notice which zone holds the most code.",
            "Open the top 2 files in the Reading Order above before touching anything else.",
            "Click any node in the Map tab to inspect its imports and exported symbols.",
        ],
    )

    # Chapter 2: Entrypoints
    entry_list = graph.entrypoints[:4] or graph.reading_order[:2]
    ch2_files = [
        _file_card(p, "Application entrypoint / front door")
        for p in entry_list
        if p in graph.files
    ]
    ch2 = TutorialChapter(
        chapter_id="ch-entrypoints",
        number=2,
        title="Where the Ride Starts (Entrypoints)",
        subtitle="Every codebase has a front door. Stop climbing through the chimney.",
        narrative=(
            f"We detected {len(graph.entrypoints)} entrypoint file(s) where execution, CLI commands, or HTTP routes begin. "
            "Reading entrypoints first tells you how configuration loads and which services get wired together."
        ),
        key_files=ch2_files,
        tasks=[
            "Trace how arguments, HTTP requests, or UI events enter the first entrypoint file.",
            "Check which configuration or service modules are imported at startup.",
        ],
    )

    # Chapter 3: Follow the Data
    ch3_files: list[dict[str, object]] = []
    seen_ch3: set[str] = set()
    if journeys:
        primary = journeys[0]
        hop_chain = " -> ".join(f"{h.file_path}::{h.symbol}" for h in primary.hops)
        ch3_narrative = (
            f"Primary traced data journey: {primary.title}. "
            f"Path: {hop_chain}. Final sink: {primary.sink_summary}."
        )
        for hop in primary.hops:
            if hop.file_path in graph.files and hop.file_path not in seen_ch3:
                seen_ch3.add(hop.file_path)
                ch3_files.append(_file_card(hop.file_path, f"Step {hop.step} ({hop.role}): {hop.detail}"))
    else:
        ch3_narrative = (
            "No explicit HTTP or CLI data journeys were matched automatically. "
            "Use `whereami trace <repo> <function_name>` to trace from any specific symbol."
        )
    ch3 = TutorialChapter(
        chapter_id="ch-dataflow",
        number=3,
        title="Follow the Data (Ingress to Sink)",
        subtitle="Watch one real payload travel from front door to storage.",
        narrative=ch3_narrative,
        key_files=ch3_files,
        tasks=[
            "Open the Data Flows tab and step through each hop in the primary journey.",
            "Note where input validation happens and where state is finally persisted or returned.",
        ],
    )

    # Chapter 4: Load-Bearing Pillars
    ch4_files = [
        _file_card(
            p,
            f"Imported by {graph.files[p].fan_in} file(s). {blast_radius_quip(graph.files[p].fan_in)}",
        )
        for p in graph.hotspots[:4]
        if p in graph.files
    ]
    ch4 = TutorialChapter(
        chapter_id="ch-pillars",
        number=4,
        title="Load-Bearing Pillars (Touch Carefully)",
        subtitle="High fan-in modules where a small rename causes a big meeting.",
        narrative=(
            "These files sit at the center of the dependency graph. Many other modules import them directly "
            "or transitively. Always check `whereami connect <repo> <file>` before changing their signatures."
        ),
        key_files=ch4_files,
        tasks=[
            "Select the #1 hotspot in the Map tab and click 'Highlight Blast Radius'.",
            "Verify you know which tests cover these shared modules before refactoring them.",
        ],
    )

    # Chapter 5: Safe First Edit
    safe_leaves = [
        p
        for p, node in sorted(graph.files.items(), key=lambda kv: (kv[1].fan_in, kv[1].loc))
        if node.layer not in {"test", "config"} and node.fan_in <= 1 and not node.is_orphan
    ][:3]
    if not safe_leaves:
        safe_leaves = [p for p in graph.files if graph.files[p].layer != "test"][:2]

    test_files = [p for p, n in graph.files.items() if n.layer == "test"][:3]
    ch5_files = [_file_card(p, "Low blast-radius leaf file — safe for your first PR") for p in safe_leaves]
    test_hint = f"Run existing tests (found {len(test_files)} test file(s) such as {test_files[0]})." if test_files else "Add a small unit test alongside your first change."

    ch5 = TutorialChapter(
        chapter_id="ch-first-edit",
        number=5,
        title="Your First Safe Edit (Hands-On Playbook)",
        subtitle="Make a real contribution without waking up the whole dependency graph.",
        narrative=(
            "Start with low fan-in leaf files where your blast radius is tiny. "
            f"{test_hint}"
        ),
        key_files=ch5_files,
        tasks=[
            f"Inspect `{safe_leaves[0]}` and trace who calls it with `whereami connect . {safe_leaves[0]}`." if safe_leaves else "Pick a leaf file from the Map tab.",
            "Make a small logging, docstring, or validation improvement in a leaf module.",
            "Run the test suite and re-run `whereami scan .` to confirm no new circular imports appeared.",
        ],
    )

    chapters = [ch1, ch2, ch3, ch4, ch5]

    # Build grounded comprehension quiz questions
    quizzes: list[QuizQuestion] = []
    if graph.hotspots:
        top_hub = graph.hotspots[0]
        distractors = [p for p in graph.files if p != top_hub and graph.files[p].layer != "test"][:3]
        if distractors:
            opts = [top_hub] + distractors
            quizzes.append(
                QuizQuestion(
                    question_id="q-hotspot",
                    prompt="Which module is currently the highest load-bearing hub (most depended on) in this repository?",
                    options=opts,
                    correct_index=0,
                    explanation=(
                        f"{top_hub} has fan-in {graph.files[top_hub].fan_in} and centrality "
                        f"{graph.files[top_hub].centrality:.2f}, making it a critical shared dependency."
                    ),
                    related_file=top_hub,
                )
            )

    if journeys and len(journeys[0].hops) >= 2:
        j0 = journeys[0]
        first_hop = j0.hops[0]
        last_hop = j0.hops[-1]
        other_files = [p for p in graph.files if p != last_hop.file_path][:3]
        if other_files:
            opts = [other_files[0], last_hop.file_path] + other_files[1:3]
            quizzes.append(
                QuizQuestion(
                    question_id="q-dataflow",
                    prompt=f"In the data journey '{j0.title}', starting at {first_hop.file_path}, where does the traced flow terminate?",
                    options=opts,
                    correct_index=1,
                    explanation=f"The flow ends at {last_hop.file_path}::{last_hop.symbol} ({last_hop.detail}).",
                    related_file=last_hop.file_path,
                )
            )

    if graph.entrypoints:
        ep = graph.entrypoints[0]
        layer = graph.files[ep].layer
        other_layers = [k for k in LAYER_DESCRIPTIONS if k != layer][:3]
        opts = [other_layers[0], other_layers[1], layer, other_layers[2]]
        quizzes.append(
            QuizQuestion(
                question_id="q-layer",
                prompt=f"Which architectural layer does `{ep}` belong to?",
                options=opts,
                correct_index=2,
                explanation=f"`{ep}` is classified as `{layer}`: {LAYER_DESCRIPTIONS.get(layer, '')}",
                related_file=ep,
            )
        )

    est_minutes = max(5, min(25, 4 + len(graph.files) // 5))
    return OnboardingTour(
        repo_name=graph.repo_name,
        tagline=f"From 'Where the hell am I?' to first PR in ~{est_minutes} minutes.",
        estimated_minutes=est_minutes,
        chapters=chapters,
        quizzes=quizzes,
    )
