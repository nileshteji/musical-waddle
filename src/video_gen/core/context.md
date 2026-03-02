# Core Context

Runtime building blocks for inference.

Key files:

- `agent.py`: minimal `BaseAgent` with `prepare_llm_request()`.
- `models.py`: shared message/input/output/request/response models.
- `llm.py`: LLM client delegating to brain manager.
- `brain/handler.py`: handler protocol.
- `brain/manager.py`: resolve + retry orchestration.
- `brain/google_handler.py`: Gemini handler implementation.
- `pipeline.py`: sequential pipeline orchestration.
- `errors.py`: typed runtime errors.
