from __future__ import annotations

from pathlib import Path

from video_gen.services.artifacts import extract_artifact_refs, normalize_artifact_path


def test_normalize_artifact_path_rejects_traversal(tmp_path: Path) -> None:
    output_root = tmp_path / "output"
    output_root.mkdir()
    assert normalize_artifact_path("../secrets.txt", output_root=output_root) is None


def test_extract_artifact_refs_collects_existing_media(tmp_path: Path) -> None:
    output_root = tmp_path / "output"
    run_dir = output_root / "tasks" / "t1" / "07_frameforge"
    run_dir.mkdir(parents=True)
    video_path = run_dir / "final_video.mp4"
    video_path.write_bytes(b"test")

    refs = extract_artifact_refs(
        parsed_output={"final_video": str(video_path)},
        raw_response={"clips": [str(video_path)]},
        output_root=output_root,
    )

    assert len(refs) == 1
    assert refs[0]["relative_path"] == "tasks/t1/07_frameforge/final_video.mp4"
    assert refs[0]["media_type"] == "video"
