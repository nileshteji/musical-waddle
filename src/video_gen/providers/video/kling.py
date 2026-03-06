"""Kling video generation provider using the image-to-video API.

Supports Kling 3.0's keyframe workflow: start_frame + end_frame → video clip.
API docs: https://kling3api.com/docs
"""

from __future__ import annotations

import asyncio
import logging
import os
from typing import Any, Dict, Optional

import httpx

from ..base import ProviderConfig
from .base import VideoProvider

logger = logging.getLogger(__name__)


class KlingProvider(VideoProvider):
    """Kling image-to-video provider for keyframe-based clip generation."""

    DEFAULT_BASE_URL = "https://api.klingai.com"

    def __init__(self, config: ProviderConfig) -> None:
        super().__init__(config)
        self.base_url = (config.base_url or self.DEFAULT_BASE_URL).rstrip("/")
        self.poll_interval = (config.extra_options or {}).get("poll_interval", 10.0)
        self.max_poll_time = (config.extra_options or {}).get("max_poll_time", 600.0)

    def validate_config(self) -> bool:
        return bool(self.config.api_key)

    async def health_check(self) -> bool:
        try:
            async with httpx.AsyncClient(timeout=10) as client:
                resp = await client.get(
                    f"{self.base_url}/v1/models",
                    headers=self._headers(),
                )
                return resp.status_code == 200
        except Exception:
            return False

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.config.api_key}",
            "Content-Type": "application/json",
        }

    async def generate_video(
        self,
        prompt: str,
        duration_seconds: int = 5,
        aspect_ratio: str = "16:9",
        image_data: Optional[bytes] = None,
        **kwargs: Any,
    ) -> Dict[str, Any]:
        """Generate video from text prompt or start-frame image.

        For the keyframe workflow, pass ``start_frame_url`` and optionally
        ``end_frame_url`` in kwargs.
        """
        mode = kwargs.get("mode", "pro")
        model = self.config.model or f"kling-v3-{mode}"

        body: dict[str, Any] = {
            "model": model,
            "prompt": prompt,
            "duration": str(duration_seconds),
            "aspect_ratio": aspect_ratio,
        }

        start_frame_url = kwargs.get("start_frame_url")
        end_frame_url = kwargs.get("end_frame_url")
        if start_frame_url:
            body["image"] = start_frame_url
        if end_frame_url:
            body["image_tail"] = end_frame_url
        if kwargs.get("negative_prompt"):
            body["negative_prompt"] = kwargs["negative_prompt"]
        if kwargs.get("cfg_scale"):
            body["cfg_scale"] = kwargs["cfg_scale"]

        async with httpx.AsyncClient(timeout=self.config.timeout) as client:
            resp = await client.post(
                f"{self.base_url}/v1/videos/image-to-video",
                headers=self._headers(),
                json=body,
            )
            resp.raise_for_status()
            task_data = resp.json()

        task_id = task_data.get("data", {}).get("task_id") or task_data.get("task_id", "")
        if not task_id:
            raise ValueError(f"Kling API did not return a task_id: {task_data}")

        logger.info("Kling task submitted: %s", task_id)

        result = await self._poll_task(task_id)

        output_dir = kwargs.get("output_dir", "output")
        os.makedirs(output_dir, exist_ok=True)
        filename_prefix = kwargs.get("filename_prefix", "kling_clip")

        videos = []
        for i, video in enumerate(result.get("videos", [])):
            video_url = video.get("url", "")
            filepath = os.path.join(output_dir, f"{filename_prefix}_{i}.mp4")

            async with httpx.AsyncClient(timeout=120) as dl_client:
                dl_resp = await dl_client.get(video_url)
                dl_resp.raise_for_status()
                with open(filepath, "wb") as f:
                    f.write(dl_resp.content)

            videos.append({
                "index": i,
                "filepath": filepath,
                "url": video_url,
                "duration": video.get("duration"),
            })

        return {
            "task_id": task_id,
            "model": model,
            "prompt": prompt,
            "duration_seconds": duration_seconds,
            "aspect_ratio": aspect_ratio,
            "videos": videos,
            "video_count": len(videos),
        }

    async def _poll_task(self, task_id: str) -> dict[str, Any]:
        start = asyncio.get_event_loop().time()
        async with httpx.AsyncClient(timeout=30) as client:
            while True:
                resp = await client.get(
                    f"{self.base_url}/v1/videos/image-to-video/{task_id}",
                    headers=self._headers(),
                )
                resp.raise_for_status()
                data = resp.json().get("data", {})
                status = data.get("task_status", "")

                if status == "succeed":
                    return data.get("task_result", {})
                if status == "failed":
                    raise RuntimeError(f"Kling generation failed: {data.get('task_status_msg', '')}")

                elapsed = asyncio.get_event_loop().time() - start
                if elapsed > self.max_poll_time:
                    raise TimeoutError(f"Kling generation timed out after {elapsed:.0f}s")

                logger.debug("Kling task %s status: %s (%.0fs)", task_id, status, elapsed)
                await asyncio.sleep(self.poll_interval)

    async def generate_clip_from_keyframes(
        self,
        start_frame_url: str,
        end_frame_url: str | None,
        motion_prompt: str,
        duration_seconds: int = 5,
        aspect_ratio: str = "16:9",
        **kwargs: Any,
    ) -> Dict[str, Any]:
        """High-level helper for the keyframe → clip workflow."""
        return await self.generate_video(
            prompt=motion_prompt,
            duration_seconds=duration_seconds,
            aspect_ratio=aspect_ratio,
            start_frame_url=start_frame_url,
            end_frame_url=end_frame_url,
            **kwargs,
        )

    async def generate_multi_clip(
        self,
        scenes: list[dict[str, Any]],
        aspect_ratio: str = "16:9",
        output_dir: str = "output",
        **kwargs: Any,
    ) -> Dict[str, Any]:
        """Generate multiple clips in parallel from keyframe pairs."""
        if not scenes:
            raise ValueError("No scenes provided for Kling generation")

        os.makedirs(output_dir, exist_ok=True)

        async def _gen_one(idx: int, scene: dict[str, Any]) -> Dict[str, Any]:
            logger.info("Generating Kling clip %d/%d", idx + 1, len(scenes))
            return await self.generate_video(
                prompt=scene.get("motion_prompt", scene.get("prompt", "")),
                duration_seconds=scene.get("duration_seconds", 5),
                aspect_ratio=scene.get("aspect_ratio", aspect_ratio),
                start_frame_url=scene.get("start_frame_url"),
                end_frame_url=scene.get("end_frame_url"),
                output_dir=output_dir,
                filename_prefix=f"scene_{idx}",
                mode=scene.get("mode", "pro"),
                negative_prompt=scene.get("negative_prompt"),
                **kwargs,
            )

        results = await asyncio.gather(
            *[_gen_one(i, s) for i, s in enumerate(scenes)],
            return_exceptions=True,
        )

        clips = []
        for r in results:
            if isinstance(r, BaseException):
                logger.error("Clip generation failed: %s", r)
                continue
            clips.append(r)

        return {
            "clip_count": len(clips),
            "clips": clips,
            "output_dir": output_dir,
        }
