"""Command-line entrypoint for running video-gen pipelines."""

from __future__ import annotations

import argparse
import asyncio
import json
import logging
import sys
from typing import Any

from video_gen.core.env import bootstrap_env
from video_gen.pipelines import build_short_video_pipeline

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s - %(message)s",
    datefmt="%H:%M:%S",
    stream=sys.stdout,
)


async def _run(args: argparse.Namespace) -> int:
    pipeline = build_short_video_pipeline()

    initial_context: dict[str, Any] = {
        "target_duration_sec": args.duration_sec,
    }

    result = await pipeline.run(task=args.topic, initial_context=initial_context)

    output: dict[str, Any] = {
        "pipeline_name": result.pipeline_name,
        "steps_executed": [o.agent_name for o in result.outputs],
        "models_used": {step.agent_name: step.model for step in pipeline.steps},
        "final_context_keys": sorted(result.final_context.keys()),
        "run_dir": result.run_dir,
    }

    print(json.dumps(output, indent=2, default=str))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="video-gen",
        description="Run the video-gen multi-agent pipeline.",
    )
    parser.add_argument("--topic", required=True, help="Video topic/task prompt.")
    parser.add_argument(
        "--duration-sec",
        type=int,
        default=60,
        help="Requested target video duration in seconds.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    bootstrap_env()
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        return asyncio.run(_run(args))
    except KeyboardInterrupt:
        logging.getLogger(__name__).warning("Interrupted by user")
        return 130
    except Exception:
        logging.getLogger(__name__).exception("CLI execution failed")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
