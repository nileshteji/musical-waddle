from __future__ import annotations

from video_gen.cli import build_parser


def test_parser_defaults() -> None:
    parser = build_parser()
    args = parser.parse_args(["--topic", "test topic"])
    assert args.topic == "test topic"
    assert args.duration_sec == 60


def test_parser_custom_duration() -> None:
    parser = build_parser()
    args = parser.parse_args(["--topic", "t1", "--duration-sec", "16"])
    assert args.duration_sec == 16
