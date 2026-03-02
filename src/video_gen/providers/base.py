"""Base provider interface."""
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional
from dataclasses import dataclass


@dataclass
class ProviderConfig:
    """Configuration for any provider."""
    api_key: str
    model: str
    base_url: Optional[str] = None
    timeout: float = 60.0
    extra_options: Dict[str, Any] = None


class BaseProvider(ABC):
    """Base class for all providers (text LLM and video)."""
    
    def __init__(self, config: ProviderConfig):
        self.config = config
    
    @abstractmethod
    async def health_check(self) -> bool:
        """Check if provider is healthy."""
        pass
    
    @abstractmethod
    def validate_config(self) -> bool:
        """Validate provider configuration."""
        pass
