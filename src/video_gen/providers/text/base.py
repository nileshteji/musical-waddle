"""Text LLM provider interface."""
from abc import abstractmethod
from typing import Any, Dict, List, Optional
from ..base import BaseProvider


class TextProvider(BaseProvider):
    """Base class for text LLM providers."""
    
    @abstractmethod
    async def complete(
        self,
        messages: List[Dict[str, Any]],
        tools: Optional[List[Dict[str, Any]]] = None,
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
        response_format: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Send completion request to LLM.
        
        Returns dict with:
        - content: str
        - tool_calls: List[Dict] (optional)
        - usage: Dict (optional)
        """
        pass
    
    @abstractmethod
    def format_messages(self, messages: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Format messages for this provider."""
        pass
