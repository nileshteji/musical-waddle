# Tests Context

Pytest suite for pipeline, agent, and tool behavior.

Key files:

- `test_agent.py`: Base agent run loop, local tools, parse errors, and collisions.
- `test_pipeline.py`: Sequential pipeline execution and context accumulation.
- `test_tooling.py`: Tool decorator schema extraction and strict validation.
- `test_topic_researcher_agent.py`: `TopicResearcherAgent` prompt and parsing behavior.
- `test_all_agents.py`: Baseline prompt/parse contract tests for all agents.
- `test_short_video_pipeline.py`: Pipeline factory wiring and model override support.
- `test_cli.py`: CLI argument parsing and model override tests.
- `test_llm_client.py`: Provider routing and message conversion helpers.
- `test_seedance.py`: Seedance payload construction and job id extraction.

Run a single test:

```bash
pytest tests/test_cli.py -k test_parse_model_overrides
```
