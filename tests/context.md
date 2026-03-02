# Tests Context

- `test_agent.py`: Unit tests for base agent run loop, local tools, parsing errors, and collisions.
- `test_pipeline.py`: Unit test for sequential pipeline execution and context accumulation.
- `test_tooling.py`: Unit tests for tool decorator schema extraction and strict validation behavior.
- `test_topic_researcher_agent.py`: Focused tests for `TopicResearcherAgent` prompt and parsing behavior.
- `test_all_agents.py`: Baseline prompt/parse contract tests for all concrete agent implementations.
- `test_short_video_pipeline.py`: Pipeline factory tests for full step wiring and model override support.
- `test_cli.py`: CLI argument parsing and model override tests.
- `test_llm_client.py`: Unit tests for provider model routing and Anthropic message conversion helpers.
- `test_seedance.py`: Unit tests for Seedance payload construction and job id extraction.
