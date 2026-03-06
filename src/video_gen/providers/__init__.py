"""Provider package."""
from .base import BaseProvider, ProviderConfig
from .text.base import TextProvider
from .video.base import VideoProvider
from .registry import ProviderRegistry, register_provider

# Import and register providers
from .text.google_genai import GoogleGenAIProvider
from .video.kling import KlingProvider
from .video.veo import VeoProvider

# Register them
ProviderRegistry.register("google", GoogleGenAIProvider)
ProviderRegistry.register("kling", KlingProvider)
ProviderRegistry.register("veo", VeoProvider)

__all__ = [
    "BaseProvider",
    "KlingProvider",
    "ProviderConfig",
    "TextProvider",
    "VideoProvider",
    "ProviderRegistry",
    "register_provider",
    "GoogleGenAIProvider",
    "VeoProvider",
]
