# Agents Context

Concrete agents that make up the pipeline. Each agent:

- Builds a prompt with `build_prompt()`
- Parses structured output in `parse_output()`
- Returns a Pydantic result model

Key files:

- `__init__.py`: Exposes agent classes and result model types.
- `_json_utils.py`: Shared JSON parsing and context serialization helpers.
- `social_researcher.py`: Platform/audience trend research.
- `topic_researcher.py`: Evidence-aware topic brief generation.
- `brand_intake.py`: Structured brand questionnaire normalization for downstream stages.
- `script_writer.py`: Structured script generation.
- `creative.py`: Creative concepting stage with variants and recommendation.
- `image_generator.py`: Scene-level image prompt generation.
- `tts_agent.py`: Narration segmentation and voice planning.
- `video_assembler.py`: Timeline and render-plan assembly.
