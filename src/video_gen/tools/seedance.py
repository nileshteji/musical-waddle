"""Seedance video generation client and payload helpers."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import httpx


@dataclass
class SeedanceClient:
    api_key: str
    base_url: str = "https://api.seedance.ai"
    submit_path: str = "/v1/videos"
    timeout: float = 60.0

    async def submit_video(self, payload: dict[str, Any]) -> dict[str, Any]:
        if not self.api_key.strip():
            raise ValueError("Seedance API key is required.")

        url = f"{self.base_url.rstrip('/')}/{self.submit_path.lstrip('/')}"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.post(url, headers=headers, json=payload)
            response.raise_for_status()
            data = response.json()
            if not isinstance(data, dict):
                raise ValueError("Seedance response must be a JSON object.")
            return data


def build_seedance_payload(
    topic: str,
    duration_sec: int,
    final_context: dict[str, Any],
) -> dict[str, Any]:
    script_result = (final_context.get("script_writer") or {}).get("result") or {}
    image_result = (final_context.get("image_generator") or {}).get("result") or {}
    assembly_result = (final_context.get("video_assembler") or {}).get("result") or {}

    title = script_result.get("title") or assembly_result.get("title") or topic
    hook = script_result.get("intro_hook") or ""
    art_direction = image_result.get("art_direction") or "cinematic"
    prompts = image_result.get("prompts") or []
    render_settings = assembly_result.get("render_settings") or {}

    scene_prompts = [item.get("prompt", "") for item in prompts if isinstance(item, dict) and item.get("prompt")]
    prompt_text = "\n".join(part for part in [hook, *scene_prompts] if part).strip()
    if not prompt_text:
        prompt_text = topic

    return {
        "title": title,
        "prompt": prompt_text,
        "duration_sec": duration_sec,
        "style": art_direction,
        "render_settings": render_settings,
        "metadata": {
            "source": "video-gen",
            "topic": topic,
            "scene_prompt_count": len(scene_prompts),
        },
    }


def extract_seedance_job_id(response_data: dict[str, Any]) -> str | None:
    for key in ("job_id", "id", "video_id", "task_id"):
        value = response_data.get(key)
        if isinstance(value, str) and value:
            return value
    return None

