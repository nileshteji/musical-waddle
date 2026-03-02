"""Provider registry for managing provider instances."""
from typing import Any, Dict, Type, Optional
from .base import BaseProvider, ProviderConfig


class ProviderRegistry:
    """Registry for provider implementations."""
    
    _providers: Dict[str, Type[BaseProvider]] = {}
    
    @classmethod
    def register(cls, name: str, provider_class: Type[BaseProvider]):
        """Register a provider class."""
        cls._providers[name] = provider_class
        return provider_class
    
    @classmethod
    def get(cls, name: str) -> Optional[Type[BaseProvider]]:
        """Get provider class by name."""
        return cls._providers.get(name)
    
    @classmethod
    def create(cls, name: str, config: ProviderConfig) -> BaseProvider:
        """Create provider instance."""
        provider_class = cls.get(name)
        if not provider_class:
            raise ValueError(f"Unknown provider: {name}")
        return provider_class(config)
    
    @classmethod
    def list_providers(cls) -> list[str]:
        """List all registered provider names."""
        return list(cls._providers.keys())


def register_provider(name: str):
    """Decorator to register a provider."""
    def decorator(cls):
        ProviderRegistry.register(name, cls)
        return cls
    return decorator
