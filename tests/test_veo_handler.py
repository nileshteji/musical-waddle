from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

import video_gen.core.brain.veo_video_handler as veo_module
from video_gen.core.brain.veo_video_handler import VeoVideoBrainHandler
from video_gen.core.models import VideoGenerationRequest, VideoGenerationResponse


@pytest.mark.asyncio
async def test_veo_submit_uses_direct_sdk_client(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    captured: dict[str, Any] = {}

    class _FakeClient:
        def __init__(self, api_key: str, http_options: dict[str, Any]) -> None:
            captured["api_key"] = api_key
            captured["http_options"] = http_options

    monkeypatch.setattr(veo_module, "genai", SimpleNamespace(Client=_FakeClient))
    monkeypatch.setattr(veo_module, "types", SimpleNamespace())

    handler = VeoVideoBrainHandler()

    async def _fake_generate_multi_clip(
        client: Any,
        model: str,
        scenes: list[dict[str, Any]],
        aspect_ratio: str,
        output_dir: str,
        poll_interval: float,
        max_poll_time: float,
        person_generation: str,
    ) -> dict[str, Any]:
        captured["client_type"] = type(client).__name__
        captured["model"] = model
        captured["scenes"] = scenes
        captured["aspect_ratio"] = aspect_ratio
        captured["output_dir"] = output_dir
        captured["poll_interval"] = poll_interval
        captured["max_poll_time"] = max_poll_time
        captured["person_generation"] = person_generation
        return {
            "clips": [
                {"videos": [{"filepath": str(tmp_path / "scene_0.mp4")}]},
                {"videos": [{"filepath": str(tmp_path / "scene_1.mp4")}]},
            ]
        }

    monkeypatch.setattr(handler, "_generate_multi_clip", _fake_generate_multi_clip)

    request = VideoGenerationRequest(
        provider="veo",
        api_key="veo-key",
        model="veo-custom",
        prompt_bundle={"scenes": [{"prompt": "p1"}], "aspect_ratio": "9:16"},
        output_dir=str(tmp_path),
        timeout_sec=123.0,
        poll_interval_sec=4.0,
        provider_extra={"person_generation": "allow_all"},
    )

    result = await handler.submit(request)

    assert captured["api_key"] == "veo-key"
    assert captured["http_options"] == {"api_version": "v1beta"}
    assert captured["client_type"] == "_FakeClient"
    assert captured["model"] == "veo-custom"
    assert captured["person_generation"] == "allow_all"
    assert result.status == "completed"
    assert result.clips == [str(tmp_path / "scene_0.mp4"), str(tmp_path / "scene_1.mp4")]
    assert result.metadata["video_count"] == 2


@pytest.mark.asyncio
async def test_veo_generate_video_polls_downloads_and_saves(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    class _FakeGenerateVideosConfig:
        def __init__(self, **kwargs: Any) -> None:
            self.kwargs = kwargs

    class _FakeGenerateVideosSource:
        def __init__(self, prompt: str) -> None:
            self.prompt = prompt

    monkeypatch.setattr(
        veo_module,
        "types",
        SimpleNamespace(
            GenerateVideosConfig=_FakeGenerateVideosConfig,
            GenerateVideosSource=_FakeGenerateVideosSource,
        ),
    )

    class _FakeVideoAsset:
        def __init__(self) -> None:
            self.uri = "gs://bucket/video.mp4"
            self.saved_paths: list[str] = []

        def save(self, filepath: str) -> None:
            self.saved_paths.append(filepath)

    class _FakeGeneratedVideo:
        def __init__(self, video: _FakeVideoAsset) -> None:
            self.video = video

    class _FakeOperation:
        def __init__(self, done: bool, result: Any) -> None:
            self.done = done
            self.result = result

    video_asset = _FakeVideoAsset()
    done_operation = _FakeOperation(
        done=True,
        result=SimpleNamespace(generated_videos=[_FakeGeneratedVideo(video_asset)]),
    )
    pending_operation = _FakeOperation(done=False, result=None)

    class _FakeModels:
        def __init__(self) -> None:
            self.calls: list[dict[str, Any]] = []

        def generate_videos(self, **kwargs: Any) -> _FakeOperation:
            self.calls.append(kwargs)
            return pending_operation

    class _FakeOperations:
        def __init__(self) -> None:
            self.calls = 0

        def get(self, operation: _FakeOperation) -> _FakeOperation:
            self.calls += 1
            return done_operation

    class _FakeFiles:
        def __init__(self) -> None:
            self.downloaded: list[Any] = []

        def download(self, file: Any) -> None:
            self.downloaded.append(file)

    client = SimpleNamespace(
        models=_FakeModels(),
        operations=_FakeOperations(),
        files=_FakeFiles(),
    )

    handler = VeoVideoBrainHandler()
    result = await handler._generate_video(
        client=client,
        model="veo-2.0-generate-001",
        prompt="scene prompt",
        duration_seconds=8,
        aspect_ratio="16:9",
        output_dir=str(tmp_path),
        filename_prefix="scene_0",
        poll_interval=0.0,
        max_poll_time=10.0,
        person_generation="allow_all",
    )

    assert client.models.calls
    assert client.operations.calls == 1
    assert len(client.files.downloaded) == 1
    assert result["video_count"] == 1
    assert result["videos"][0]["filepath"].endswith("scene_0_0.mp4")
    assert video_asset.saved_paths[0].endswith("scene_0_0.mp4")


@pytest.mark.asyncio
async def test_veo_finalize_concatenates_multiple_clips(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    captured: dict[str, Any] = {}

    def _fake_concatenate_clips(clips: list[str], output_path: str) -> str:
        captured["clips"] = clips
        captured["output_path"] = output_path
        return str(tmp_path / "final.mp4")

    monkeypatch.setattr(veo_module, "concatenate_clips", _fake_concatenate_clips)
    handler = VeoVideoBrainHandler()

    result = VideoGenerationResponse(
        provider="veo",
        status="completed",
        clips=[str(tmp_path / "a.mp4"), str(tmp_path / "b.mp4")],
        metadata={"video_count": 2},
    )
    request = VideoGenerationRequest(
        provider="veo",
        api_key="k",
        prompt_bundle={},
        output_dir=str(tmp_path),
    )

    finalized = await handler.finalize(result, request)

    assert captured["clips"] == [str(tmp_path / "a.mp4"), str(tmp_path / "b.mp4")]
    assert captured["output_path"] == str(tmp_path / "final_video.mp4")
    assert finalized.output_path == str(tmp_path / "final.mp4")
