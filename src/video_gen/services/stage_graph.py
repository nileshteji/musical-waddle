"""Global stage graph defaults and graph helpers."""

from __future__ import annotations

from collections import deque

DEFAULT_STAGE_GRAPH: dict[str, list[str]] = {
    "brand_intake": [],
    "social_researcher": ["brand_intake"],
    "topic_researcher": ["social_researcher"],
    "script_writer": ["topic_researcher"],
    "creative": ["script_writer"],
    "tts_agent": ["creative"],
    "image_generator": ["tts_agent"],
    "video_assembler": ["image_generator"],
    "frameforge_veo": ["video_assembler"],
}


def topological_stage_order(stage_graph: dict[str, list[str]]) -> list[str]:
    """Return a stable topological order for the given stage graph."""
    indegree: dict[str, int] = {stage: 0 for stage in stage_graph}
    children: dict[str, list[str]] = {stage: [] for stage in stage_graph}

    for stage, deps in stage_graph.items():
        for dep in deps:
            if dep not in indegree:
                raise ValueError(f"Unknown dependency stage '{dep}' for stage '{stage}'")
            indegree[stage] += 1
            children[dep].append(stage)

    queue: deque[str] = deque([stage for stage, d in indegree.items() if d == 0])
    ordered: list[str] = []

    while queue:
        stage = queue.popleft()
        ordered.append(stage)
        for child in children[stage]:
            indegree[child] -= 1
            if indegree[child] == 0:
                queue.append(child)

    if len(ordered) != len(stage_graph):
        raise ValueError("Stage graph contains a cycle")

    return ordered


def collect_ancestor_stages(stage: str, stage_graph: dict[str, list[str]]) -> list[str]:
    """Return all transitive dependencies for *stage* in dependency-first order."""
    seen: set[str] = set()
    ordered: list[str] = []

    def _walk(node: str) -> None:
        for dep in stage_graph.get(node, []):
            if dep in seen:
                continue
            _walk(dep)
            seen.add(dep)
            ordered.append(dep)

    _walk(stage)
    return ordered
