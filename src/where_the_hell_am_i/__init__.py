"""Where the Hell Am I? — Understand any codebase without reading 500 files."""

__version__ = "0.1.0"
__app_name__ = "Where the Hell Am I?"
__command__ = "whereami"

from .graph_engine import build_codebase_graph, explain_target, find_shortest_path
from .tracer import trace_data_flows
from .tutorial import build_onboarding_tour

__all__ = [
    "__version__",
    "__app_name__",
    "__command__",
    "build_codebase_graph",
    "explain_target",
    "find_shortest_path",
    "trace_data_flows",
    "build_onboarding_tour",
]
