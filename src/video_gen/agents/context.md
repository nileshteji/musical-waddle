# Agents Context

Concrete agents that make up the pipeline. Each agent:

- Builds prompts via `system_prompt()` and `user_prompt()`
- Parses structured output in `parse_output()`
- Returns a Pydantic result model

Key files:

- `__init__.py`: Exposes agent classes and result model types.
- `_json_utils.py`: Shared JSON parsing and context serialization helpers.
- `social_researcher.py`: Platform/audience trend research (`LLMTool.SEARCH` enabled by default).
- `topic_researcher.py`: Evidence-aware topic brief generation (`LLMTool.SEARCH` enabled by default).
- `script_writer.py`: Structured script generation.
- `creative.py`: Creative concepting stage with variants and recommendation.
- `image_generator.py`: Scene-level image prompt generation.
- `tts_agent.py`: Narration segmentation and voice planning.
- `video_assembler.py`: Timeline and render-plan assembly.
- `frameforge_agent.py`: Veo/Seedance video generation execution agents.
