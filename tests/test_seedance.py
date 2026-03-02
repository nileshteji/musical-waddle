from __future__ import annotations

from video_gen.tools import build_seedance_payload, extract_seedance_job_id


def test_build_seedance_payload_from_context() -> None:
    final_context = {
        "script_writer": {"result": {"title": "AI Agents", "intro_hook": "Stop wasting time"}},
        "image_generator": {
            "result": {
                "art_direction": "cinematic neon",
                "prompts": [
                    {"scene_id": "s1", "prompt": "Developer shipping fast"},
                    {"scene_id": "s2", "prompt": "Graphs rising"},
                ],
            }
        },
        "video_assembler": {"result": {"render_settings": {"fps": 30, "resolution": "1920x1080"}}},
    }
    payload = build_seedance_payload(topic="AI automation", duration_sec=60, final_context=final_context)
    assert payload["title"] == "AI Agents"
    assert payload["duration_sec"] == 60
    assert "Stop wasting time" in payload["prompt"]
    assert payload["style"] == "cinematic neon"


def test_extract_seedance_job_id_supports_multiple_keys() -> None:
    assert extract_seedance_job_id({"job_id": "job_1"}) == "job_1"
    assert extract_seedance_job_id({"id": "id_2"}) == "id_2"
    assert extract_seedance_job_id({"task_id": "task_3"}) == "task_3"
    assert extract_seedance_job_id({"x": 1}) is None

