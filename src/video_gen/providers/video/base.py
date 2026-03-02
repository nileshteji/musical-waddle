"""Video generation provider interface."""
from abc import abstractmethod
from typing import Any, Dict, Optional
from ..base import BaseProvider


class VideoProvider(BaseProvider):
    """Base class for video generation providers."""
    
    @abstractmethod
    async def generate_video(
        self,
        prompt: str,
        duration_seconds: int = 8,
        aspect_ratio: str = "16:9",
        image_data: Optional[bytes] = None,
        **kwargs
    ) -> Dict[str, Any]:
        """Generate video from prompt.
        
        Returns dict with:
        - video_url: str (optional)
        - video_bytes: bytes (optional)
        - metadata: Dict
        """
        pass
