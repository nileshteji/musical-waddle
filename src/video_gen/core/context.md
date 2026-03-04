# Core Context

Runtime building blocks for inference.

Key files:

- `agent.py`: category bases (`BaseTextAgent`, `BaseImageAgent`, `BaseVideoAgent`).
- `models.py`: shared message/input/output/request/response models, including `LLMTool`.
- `llm.py`: unified client delegating text/image/video requests to brain manager.
- `brain/handler.py`: handler protocol.
- `brain/manager.py`: resolve + retry orchestration for text, image, and video.
- `brain/google_handler.py`: Gemini SDK-backed handler with search tool mapping.
- `brain/openai_handler.py`: OpenAI SDK-backed handler with chat/responses path switching.
- `brain/anthropic_handler.py`: Anthropic SDK-backed handler with web search/fetch mapping.
- `brain/veo_video_handler.py`: Veo video generation handler.
- `brain/seedance_video_handler.py`: Seedance video generation handler.
- `pipeline.py`: sequential pipeline orchestration.
- `errors.py`: typed runtime errors.
