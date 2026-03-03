"""Provider package."""
from .base import BaseProvider, ProviderConfig
from .text.base import TextProvider
from .text.anthropic_provider import AnthropicTextProvider
from .video.base import VideoProvider
from .registry import ProviderRegistry, register_provider

# Import and register providers
from .text.google_genai import GoogleGenAIProvider
from .text.openai_provider import OpenAITextProvider
from .video.veo import VeoProvider

# Register them
ProviderRegistry.register("google", GoogleGenAIProvider)
ProviderRegistry.register("openai", OpenAITextProvider)
ProviderRegistry.register("anthropic", AnthropicTextProvider)
ProviderRegistry.register("veo", VeoProvider)

__all__ = [
    "BaseProvider",
    "ProviderConfig",
    "TextProvider",
    "VideoProvider",
    "ProviderRegistry",
    "register_provider",
    "GoogleGenAIProvider",
    "OpenAITextProvider",
    "AnthropicTextProvider",
    "VeoProvider"
]
