# Core Context

Runtime building blocks for inference.

Key files:

- `agent.py`: minimal `BaseAgent` with `prepare_llm_request()`.
- `models.py`: shared message/input/output/request/response models, including `LLMTool`.
- `llm.py`: LLM client delegating to brain manager.
- `brain/handler.py`: handler protocol.
- `brain/manager.py`: resolve + retry orchestration.
- `brain/google_handler.py`: Gemini SDK-backed handler with search tool mapping.
- `brain/openai_handler.py`: OpenAI SDK-backed handler with chat/responses path switching.
- `brain/anthropic_handler.py`: Anthropic SDK-backed handler with web search/fetch mapping.
- `pipeline.py`: sequential pipeline orchestration.
- `errors.py`: typed runtime errors.
