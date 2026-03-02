from __future__ import annotations

import pytest

from video_gen.cli import _resolve_agent_model_overrides, build_parser, parse_model_overrides


def test_parse_model_overrides_valid() -> None:
    overrides = parse_model_overrides(
        [
            "script_writer=google/gemini-2.5-flash",
            "topic_researcher=openai/gpt-4.1",
        ]
    )
    assert overrides["script_writer"] == "google/gemini-2.5-flash"
    assert overrides["topic_researcher"] == "openai/gpt-4.1"


def test_parse_model_overrides_invalid() -> None:
    with pytest.raises(ValueError):
        parse_model_overrides(["bad-format"])


def test_parser_defaults() -> None:
    parser = build_parser()
    args = parser.parse_args(["--topic", "test topic"])
    assert args.topic == "test topic"
    assert args.duration_sec == 60
    assert args.video_provider == "none"
    assert args.api_key == ""


def test_parser_with_api_key() -> None:
    parser = build_parser()
    args = parser.parse_args(["--topic", "t1", "--api-key", "sk-test-key"])
    assert args.api_key == "sk-test-key"


def test_resolve_agent_model_overrides_from_explicit_flags() -> None:
    parser = build_parser()
    args = parser.parse_args(
        [
            "--topic",
            "t1",
            "--topic-model",
            "google/gemini-2.5-flash",
            "--assembly-model",
            "openai/gpt-4.1",
        ]
    )
    overrides = _resolve_agent_model_overrides(args)
    assert overrides["topic_researcher"] == "google/gemini-2.5-flash"
    assert overrides["video_assembler"] == "openai/gpt-4.1"
