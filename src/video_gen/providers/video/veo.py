"""Veo video generation provider."""
import asyncio
import logging
import os
from typing import Any, Dict, Optional
from google import genai
from google.genai import types
from .base import VideoProvider
from ..base import ProviderConfig

logger = logging.getLogger(__name__)


class VeoProvider(VideoProvider):
    """Google Veo video generation provider."""
    
    def __init__(self, config: ProviderConfig):
        super().__init__(config)
        self.client = genai.Client(
            api_key=config.api_key,
            http_options={"api_version": "v1beta"},
        )
        self.poll_interval = config.extra_options.get("poll_interval", 10.0) if config.extra_options else 10.0
        self.max_poll_time = config.extra_options.get("max_poll_time", 600.0) if config.extra_options else 600.0
    
    def validate_config(self) -> bool:
        return bool(self.config.api_key and self.config.model)
    
    async def health_check(self) -> bool:
        try:
            self.client.models.list()
            return True
        except Exception:
            return False
    
    async def generate_video(
        self,
        prompt: str,
        duration_seconds: int = 8,
        aspect_ratio: str = "16:9",
        image_data: Optional[bytes] = None,
        **kwargs
    ) -> Dict[str, Any]:
        """Generate video using Veo."""

        if duration_seconds < 5:
            duration_seconds = 5
        elif duration_seconds > 8:
            duration_seconds = 8
        
        # Prepare image if provided
        image = None
        if image_data:
            # Determine mime type
            mime_type = kwargs.get("image_mime_type", "image/png")
            image = types.Image.from_bytes(data=image_data, mime_type=mime_type)
        
        # Build config
        person_generation = kwargs.get("person_generation", "allow_all")
        config = types.GenerateVideosConfig(
            person_generation=person_generation,
            aspect_ratio=aspect_ratio,
            number_of_videos=1,
            duration_seconds=duration_seconds,
            resolution="720p",
        )
        
        # Start generation
        source_kwargs = {"prompt": prompt}
        if image:
            source_kwargs["image"] = image

        source_type = getattr(types, "GenerateVideosSource", None) or getattr(types, "VideoGenerationSource", None)
        if source_type:
            operation = self.client.models.generate_videos(
                model=self.config.model,
                source=source_type(**source_kwargs),
                config=config,
            )
        else:
            operation = self.client.models.generate_videos(
                model=self.config.model,
                prompt=prompt,
                image=image,
                config=config,
            )
        
        # Poll for completion
        start_time = asyncio.get_event_loop().time()
        while not operation.done:
            await asyncio.sleep(self.poll_interval)
            operation = self.client.operations.get(operation)
            
            elapsed = asyncio.get_event_loop().time() - start_time
            if elapsed > self.max_poll_time:
                raise TimeoutError(f"Video generation timed out after {elapsed}s")
        
        # Extract results
        result = operation.result
        if not result or not result.generated_videos:
            raise ValueError("No video was generated")
        
        # Save to output/ directory
        output_dir = kwargs.get("output_dir", "output")
        os.makedirs(output_dir, exist_ok=True)
        filename_prefix = kwargs.get("filename_prefix", "video")
        
        videos = []
        for i, generated_video in enumerate(result.generated_videos):
            self.client.files.download(file=generated_video.video)
            filename = f"{filename_prefix}_{i}.mp4"
            filepath = os.path.join(output_dir, filename)
            generated_video.video.save(filepath)
            
            videos.append({
                "index": i,
                "filepath": filepath,
                "uri": getattr(generated_video.video, "uri", None),
            })
        
        return {
            "model": self.config.model,
            "prompt": prompt,
            "duration_seconds": duration_seconds,
            "aspect_ratio": aspect_ratio,
            "resolution": "720p",
            "videos": videos,
            "video_count": len(videos)
        }

    async def generate_multi_clip(
        self,
        scenes: list[dict[str, Any]],
        aspect_ratio: str = "16:9",
        output_dir: str = "output",
        **kwargs
    ) -> Dict[str, Any]:
        """Generate multiple video clips in parallel."""
        if not scenes:
            raise ValueError("No scenes provided for video generation")

        os.makedirs(output_dir, exist_ok=True)

        async def _generate_one(idx: int, scene: dict[str, Any]) -> Dict[str, Any]:
            logger.info(f"   🎞️  Generating clip {idx + 1}/{len(scenes)}")
            return await self.generate_video(
                prompt=scene.get("prompt", ""),
                duration_seconds=scene.get("duration_seconds", 8),
                aspect_ratio=aspect_ratio,
                output_dir=output_dir,
                filename_prefix=f"scene_{idx}",
                **kwargs,
            )

        results = await asyncio.gather(*[_generate_one(i, scene) for i, scene in enumerate(scenes)])
        return {
            "clip_count": len(results),
            "clips": results,
            "output_dir": output_dir,
        }
