# Providers Context

Provider registry and implementations for LLM and video backends.

Key files:

- `__init__.py`: Registers built-in providers.
- `registry.py`: `ProviderRegistry` for creating providers by name.
- `base.py`: Base provider types and shared config.
- `text/`: Text/LLM providers (Google GenAI, OpenAI, Anthropic).
- `video/`: Video providers (currently Veo).

Add new providers by implementing the appropriate base class and registering in `__init__.py`.
