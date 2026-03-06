# Services Context

Service orchestration for task/stage command execution and context hydration.

- `stage_graph.py`: Global stage graph defaults and graph traversal helpers.
- `agent_registry.py`: Stage-to-agent factory map.
- `context_hydrator.py`: Builds CLI-compatible context from task history.
- `errors.py`: Typed service errors mapped to API responses.
- `plane_engine.py`: Core one-plane command/query orchestration.
