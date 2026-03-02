"""Google Veo video generation client and payload helpers."""

from __future__ import annotations

import asyncio
import os
import subprocess
import tempfile
from typing import Any

from google import genai
from google.genai import types


class VeoClient:
    """Google Veo video generation client.

    Uses the Google GenAI SDK to generate videos from text prompts and images
    using the Veo 3.1 model.
    """

    _default_model = "veo-2.0-generate-001"

    def __init__(
        self,
        api_key: str,
        model: str | None = None,
        poll_interval: float = 10.0,
        max_poll_time: float = 600.0,
    ) -> None:
        self.api_key = api_key
        self.model = model or self._default_model
        self.poll_interval = poll_interval
        self.max_poll_time = max_poll_time

        if not self.api_key.strip():
            raise ValueError("Veo API key is required.")

        self._client = genai.Client(api_key=self.api_key)

    async def generate_video(
        self,
        prompt: str,
        image_bytes: bytes | None = None,
        image_mime_type: str | None = None,
        duration_seconds: int = 8,
        aspect_ratio: str = "16:9",
        enhance_prompt: bool = True,
        number_of_videos: int = 1,
    ) -> dict[str, Any]:
        """Generate a video from text prompt and optional image.

        Args:
            prompt: Text description of the video to generate
            image_bytes: Optional image data to use as first frame
            image_mime_type: MIME type of the image (e.g., 'image/png')
            duration_seconds: Video duration (5 or 8 seconds for Veo 3.1)
            aspect_ratio: '16:9' or '9:16'
            enhance_prompt: Whether to let Veo enhance the prompt
            number_of_videos: Number of videos to generate (1-4)

        Returns:
            Response dict containing video URLs or data
        """
        if duration_seconds < 5:
            duration_seconds = 5
        elif duration_seconds > 8:
            duration_seconds = 8

        # Prepare image if provided
        image = None
        if image_bytes and image_mime_type:
            image = types.Image.from_bytes(data=image_bytes, mime_type=image_mime_type)

        # Build config
        config = types.GenerateVideosConfig(
            number_of_videos=number_of_videos,
            duration_seconds=duration_seconds,
            aspect_ratio=aspect_ratio,
            enhance_prompt=enhance_prompt,
            person_generation="allow_all",  # Allow adult faces, block children
        )

        # Start generation (sync call that returns an operation)
        operation = self._client.models.generate_videos(
            model=self.model,
            prompt=prompt,
            image=image,
            config=config,
        )

        # Poll for completion (async)
        start_time = asyncio.get_event_loop().time()
        while not operation.done:
            await asyncio.sleep(self.poll_interval)
            operation = self._client.operations.get(operation)

            elapsed = asyncio.get_event_loop().time() - start_time
            if elapsed > self.max_poll_time:
                raise TimeoutError(f"Video generation timed out after {elapsed}s")

        # Extract results
        if not operation.response or not operation.response.generated_videos:
            raise ValueError("No video was generated")

        # Download and return video info
        videos = []
        for i, generated_video in enumerate(operation.response.generated_videos):
            video = generated_video.video
            # Download the video bytes
            video_bytes = self._client.files.download(file=video)

            videos.append({
                "index": i,
                "mime_type": video.mime_type if hasattr(video, "mime_type") else "video/mp4",
                "video_bytes": video_bytes,
            })

        return {
            "model": self.model,
            "prompt": prompt,
            "duration_seconds": duration_seconds,
            "aspect_ratio": aspect_ratio,
            "videos": videos,
            "video_count": len(videos),
        }


def build_veo_payload(
    topic: str,
    duration_sec: int,
    final_context: dict[str, Any],
    aspect_ratio: str = "16:9",
) -> dict[str, Any]:
    """Build Veo video generation payload from pipeline context.

    Args:
        topic: Original video topic
        duration_sec: Target duration in seconds
        final_context: Pipeline context with script, image, and assembly results
        aspect_ratio: Video aspect ratio ('16:9' or '9:16')

    Returns:
        Dict with prompt, duration, and metadata for VeoClient.generate_video()
    """
    script_result = (final_context.get("script_writer") or {}).get("result") or {}
    image_result = (final_context.get("image_generator") or {}).get("result") or {}
    assembly_result = (final_context.get("video_assembler") or {}).get("result") or {}

    # Build rich prompt from script and art direction
    title = script_result.get("title") or assembly_result.get("title") or topic
    intro_hook = script_result.get("intro_hook") or ""
    art_direction = image_result.get("art_direction") or "cinematic, professional quality"
    prompts = image_result.get("prompts") or []

    scenes: list[dict[str, Any]] = []
    clip_plan = final_context.get("veo_clip_plan") or []
    source_items = prompts or (script_result.get("sections") or [])
    for item in source_items:
        if not isinstance(item, dict):
            continue
        prompt_text = item.get("prompt") or item.get("visual_intent") or ""
        if not prompt_text:
            continue
        duration = int(item.get("duration_sec", 8))
        duration = min(max(duration, 5), 8)
        scenes.append({"prompt": prompt_text, "duration_seconds": duration})

    if clip_plan:
        planned_len = min(len(clip_plan), len(scenes))
        scenes = scenes[:planned_len]
        for idx in range(planned_len):
            scenes[idx]["duration_seconds"] = clip_plan[idx]

    # Fallback: if no scenes available, build a single prompt
    scene_descriptions = []
    for item in prompts:
        if isinstance(item, dict):
            prompt_text = item.get("prompt", "")
            style = item.get("style", "")
            if prompt_text:
                if style:
                    scene_descriptions.append(f"{prompt_text} ({style})")
                else:
                    scene_descriptions.append(prompt_text)

    video_prompt_parts = [intro_hook] if intro_hook else []
    video_prompt_parts.append(f"A {duration_sec}-second video about: {topic}")

    if scene_descriptions:
        video_prompt_parts.append("Visual style: " + art_direction)
        video_prompt_parts.append("Key scenes include: " + "; ".join(scene_descriptions[:3]))

    video_prompt = " ".join(video_prompt_parts).strip()

    veo_duration = min(duration_sec, 8)
    if veo_duration < 5:
        veo_duration = 5

    return {
        "prompt": video_prompt,
        "duration_seconds": veo_duration,
        "aspect_ratio": aspect_ratio,
        "scenes": scenes,
        "metadata": {
            "title": title,
            "topic": topic,
            "art_direction": art_direction,
            "scene_count": len(scenes),
            "clip_plan": clip_plan,
            "requested_duration": duration_sec,
        },
    }


def concatenate_clips(clip_paths: list[str], output_path: str = "output/final_video.mp4") -> str:
    """Concatenate video clips using ffmpeg."""
    if not clip_paths:
        raise ValueError("No clip paths provided for concatenation")

    output_dir = os.path.dirname(os.path.abspath(output_path))
    if output_dir:
        os.makedirs(output_dir, exist_ok=True)

    with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False) as handle:
        for path in clip_paths:
            handle.write(f"file '{os.path.abspath(path)}'\n")
        filelist_path = handle.name

    try:
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-f",
                "concat",
                "-safe",
                "0",
                "-i",
                filelist_path,
                "-c",
                "copy",
                output_path,
            ],
            check=True,
            capture_output=True,
        )
    finally:
        os.unlink(filelist_path)

    return output_path


def extract_veo_video_url(response_data: dict[str, Any]) -> str | None:
    """Extract video URL from Veo response data.

    Note: With the GenAI SDK, videos are returned as bytes, not URLs.
    This function returns a placeholder or None since we have the bytes directly.

    Returns:
        None (videos are returned as bytes in the response, not URLs)
    """
    # Veo/GenAI SDK returns video bytes directly, not URLs
    # The actual video data is in response_data["videos"][i]["video_bytes"]
    return None
