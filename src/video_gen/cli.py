"""Command-line entrypoint for running video-gen pipelines."""
from __future__ import annotations

import argparse
import asyncio
import json
import logging
import os
import sys
import webbrowser
from typing import Any

from dotenv import load_dotenv

from video_gen.pipelines import build_short_video_pipeline
from video_gen.providers import ProviderConfig, ProviderRegistry
from video_gen.tools import SeedanceClient, build_seedance_payload, extract_seedance_job_id


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s - %(message)s",
    datefmt="%H:%M:%S",
    stream=sys.stdout,
)


AGENT_MODEL_FLAGS: dict[str, str] = {
    "topic_researcher": "topic_model",
    "social_researcher": "social_model",
    "script_writer": "script_model",
    "tts_agent": "tts_model",
    "image_generator": "image_model",
    "video_assembler": "assembly_model",
}


def _agent_label(agent_name: str) -> str:
    return agent_name.replace("_", " ").title()


def _safe_json_script(data: Any) -> str:
    payload = json.dumps(data, default=str)
    return payload.replace("</", "<\\/")


def _build_clean_task_ui_html(
    *,
    topic: str,
    duration_sec: int,
    pipeline_name: str,
    tasks: list[dict[str, Any]],
) -> str:
    tasks_json = _safe_json_script(tasks)
    title = f"{pipeline_name} · Tasks"
    return f"""<!doctype html>
<html lang=\"en\">
<head>
  <meta charset=\"utf-8\" />
  <meta name=\"viewport\" content=\"width=device-width, initial-scale=1\" />
  <title>{title}</title>
  <style>
    :root {{
      --bg: #f7f8fa;
      --card: #ffffff;
      --border: #e5e8ef;
      --text: #1f2937;
      --muted: #6b7280;
      --accent: #2563eb;
      --ok: #15803d;
      --pending: #b45309;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      color: var(--text);
      background: var(--bg);
    }}
    .shell {{
      max-width: 1100px;
      margin: 0 auto;
      padding: 24px;
    }}
    .header {{
      margin-bottom: 16px;
      padding: 16px 18px;
      border: 1px solid var(--border);
      border-radius: 12px;
      background: var(--card);
    }}
    .header h1 {{ margin: 0; font-size: 20px; }}
    .header p {{ margin: 6px 0 0; color: var(--muted); font-size: 14px; }}
    .layout {{
      display: grid;
      gap: 16px;
      grid-template-columns: minmax(280px, 360px) 1fr;
    }}
    .panel {{
      border: 1px solid var(--border);
      border-radius: 12px;
      background: var(--card);
      overflow: hidden;
      min-height: 520px;
    }}
    .panel-title {{
      margin: 0;
      padding: 14px 16px;
      font-size: 14px;
      letter-spacing: 0.02em;
      text-transform: uppercase;
      color: var(--muted);
      border-bottom: 1px solid var(--border);
    }}
    .task-list {{ list-style: none; margin: 0; padding: 8px; }}
    .task-item button {{
      width: 100%;
      text-align: left;
      border: 1px solid transparent;
      background: transparent;
      padding: 10px 12px;
      border-radius: 10px;
      cursor: pointer;
      display: grid;
      gap: 4px;
    }}
    .task-item button:hover {{ background: #f8fafc; border-color: var(--border); }}
    .task-item button.active {{ background: #eff6ff; border-color: #bfdbfe; }}
    .task-title {{ font-weight: 600; font-size: 14px; }}
    .task-sub {{ font-size: 12px; color: var(--muted); display: flex; gap: 8px; align-items: center; }}
    .badge {{
      font-size: 11px;
      font-weight: 600;
      border-radius: 999px;
      padding: 2px 8px;
      border: 1px solid;
      text-transform: uppercase;
      letter-spacing: 0.04em;
    }}
    .badge.done {{ color: var(--ok); border-color: #bbf7d0; background: #f0fdf4; }}
    .badge.pending {{ color: var(--pending); border-color: #fde68a; background: #fffbeb; }}
    .detail {{ padding: 18px; }}
    .empty {{ color: var(--muted); font-size: 14px; margin-top: 8px; }}
    .kv {{ margin: 14px 0; display: grid; gap: 10px; grid-template-columns: 110px 1fr; align-items: start; }}
    .k {{ color: var(--muted); font-size: 13px; }}
    .v {{ font-size: 14px; }}
    pre {{
      margin: 0;
      padding: 12px;
      border-radius: 10px;
      border: 1px solid var(--border);
      background: #f8fafc;
      font-size: 12px;
      overflow: auto;
      max-height: 320px;
    }}
    @media (max-width: 900px) {{
      .layout {{ grid-template-columns: 1fr; }}
      .panel {{ min-height: auto; }}
    }}
  </style>
</head>
<body>
  <div class=\"shell\">
    <section class=\"header\">
      <h1>{title}</h1>
      <p>Topic: {topic} · Duration: {duration_sec}s</p>
    </section>
    <main class=\"layout\">
      <section class=\"panel\">
        <h2 class=\"panel-title\">Tasks</h2>
        <ul class=\"task-list\" id=\"task-list\"></ul>
      </section>
      <section class=\"panel\">
        <h2 class=\"panel-title\">Task Details</h2>
        <div class=\"detail\" id=\"detail\">
          <div class=\"empty\">Click a task to view assigned agent, status, and output.</div>
        </div>
      </section>
    </main>
  </div>
  <script>
    const tasks = {tasks_json};
    const list = document.getElementById('task-list');
    const detail = document.getElementById('detail');

    const statusClass = (status) => status === 'done' ? 'done' : 'pending';

    function renderDetail(task) {{
      const output = task.output_json ? `<pre>${{task.output_json}}</pre>` : '<div class="empty">No output yet.</div>';
      detail.innerHTML = `
        <h3 style="margin:0 0 10px;font-size:20px;">${{task.title}}</h3>
        <div class="kv"><div class="k">Assigned</div><div class="v">${{task.assigned}}</div></div>
        <div class="kv"><div class="k">Status</div><div class="v"><span class="badge ${{statusClass(task.status)}}">${{task.status}}</span></div></div>
        <div class="kv"><div class="k">Task</div><div class="v">${{task.task_text}}</div></div>
        <div class="kv"><div class="k">Output</div><div class="v">${{output}}</div></div>
      `;
    }}

    tasks.forEach((task, idx) => {{
      const item = document.createElement('li');
      item.className = 'task-item';
      const btn = document.createElement('button');
      btn.innerHTML = `
        <div class="task-title">${{task.title}}</div>
        <div class="task-sub"><span>${{task.assigned}}</span><span class="badge ${{statusClass(task.status)}}">${{task.status}}</span></div>
      `;
      btn.addEventListener('click', () => {{
        [...list.querySelectorAll('button')].forEach((b) => b.classList.remove('active'));
        btn.classList.add('active');
        renderDetail(task);
      }});
      if (idx === 0) {{
        btn.classList.add('active');
        renderDetail(task);
      }}
      item.appendChild(btn);
      list.appendChild(item);
    }});
  </script>
</body>
</html>
"""


def parse_model_overrides(values: list[str]) -> dict[str, str]:
    overrides: dict[str, str] = {}
    for raw in values:
        if "=" not in raw:
            raise ValueError(f"Invalid --model override '{raw}'. Expected key=value.")
        key, value = raw.split("=", 1)
        key = key.strip()
        value = value.strip()
        if not key or not value:
            raise ValueError(f"Invalid --model override '{raw}'. Expected key=value.")
        overrides[key] = value
    return overrides


def _resolve_api_key(args: argparse.Namespace) -> str:
    if args.api_key:
        return args.api_key
    api_key = os.getenv("GOOGLE_API_KEY", "") or os.getenv("GEMINI_API_KEY", "")
    if not api_key:
        raise ValueError(
            "Missing Google API key. "
            "Set GOOGLE_API_KEY or GEMINI_API_KEY in your .env file or pass --api-key."
        )
    return api_key


def _resolve_agent_model_overrides(args: argparse.Namespace) -> dict[str, str]:
    overrides = parse_model_overrides(args.model)
    for agent_name, arg_name in AGENT_MODEL_FLAGS.items():
        value = getattr(args, arg_name, "").strip()
        if value:
            overrides[agent_name] = value
    return overrides


def _get_pipeline_agents(pipeline: Any) -> list[Any]:
    """Get all agent objects from a pipeline, supporting both DAG and legacy layouts."""
    if hasattr(pipeline, "_dag_steps"):
        return [step.agent for step in pipeline._dag_steps]
    return list(getattr(pipeline, "steps", []))


def _inject_provider_config(pipeline: Any, api_key: str, provider: str) -> None:
    for agent in _get_pipeline_agents(pipeline):
        agent.config.provider_options["api_key"] = api_key
        agent.config.provider_options["provider"] = provider


def _validate_models_for_provider(pipeline: Any, provider: str) -> None:
    if provider != "google":
        return
    invalid = []
    for agent in _get_pipeline_agents(pipeline):
        model = (agent.config.model or "").strip()
        if not model:
            continue
        if not model.lower().startswith("gemini-"):
            invalid.append((agent.config.name, model))
    if invalid:
        details = ", ".join([f"{name}={model}" for name, model in invalid])
        raise ValueError(
            "Google provider only supports Gemini models. "
            f"Invalid models: {details}. "
            "Use --model or per-agent flags to override to gemini-* models."
        )


async def _run(args: argparse.Namespace) -> int:
    veo_clip_plan: list[int] | None = None
    if args.video_provider == "veo":
        veo_clip_plan = _compute_veo_clip_plan(args.duration_sec, max_clips=3)
        logging.getLogger(__name__).info(
            "🎬 Veo clip plan: %ss (%s clips)",
            "+".join(str(x) for x in veo_clip_plan),
            len(veo_clip_plan),
        )

    api_key = _resolve_api_key(args)
    model_overrides = _resolve_agent_model_overrides(args)
    pipeline = build_short_video_pipeline(models=model_overrides or None)
    _validate_models_for_provider(pipeline, args.provider)
    _inject_provider_config(pipeline, api_key, args.provider)

    result = await pipeline.run(
        task=args.topic,
        initial_context={
            "target_duration_sec": args.duration_sec,
            "target_scene_count": len(veo_clip_plan) if veo_clip_plan else None,
            "veo_clip_plan": veo_clip_plan,
        },
    )

    seedance_data: dict[str, Any] | None = None
    veo_data: dict[str, Any] | None = None

    if args.video_provider == "seedance":
        seedance_api_key = args.seedance_api_key or os.getenv("SEEDANCE_API_KEY", "")
        if not seedance_api_key.strip():
            raise ValueError("Missing Seedance API key. Set SEEDANCE_API_KEY or pass --seedance-api-key.")

        payload = build_seedance_payload(
            topic=args.topic,
            duration_sec=args.duration_sec,
            final_context=result.final_context,
        )
        seedance_client = SeedanceClient(
            api_key=seedance_api_key,
            base_url=args.seedance_base_url,
            submit_path=args.seedance_submit_path,
            timeout=args.seedance_timeout_sec,
        )
        response = await seedance_client.submit_video(payload)
        seedance_data = {
            "request_payload": payload,
            "response": response,
            "job_id": extract_seedance_job_id(response),
        }

    elif args.video_provider == "veo":
        veo_api_key = args.veo_api_key or os.getenv("VEO_API_KEY", "") or os.getenv("GOOGLE_API_KEY", "")
        if not veo_api_key.strip():
            raise ValueError("Missing Veo API key. Set VEO_API_KEY or GOOGLE_API_KEY, or pass --veo-api-key.")

        provider_config = ProviderConfig(
            api_key=veo_api_key,
            model=args.veo_model,
            extra_options={
                "poll_interval": args.veo_poll_interval,
                "max_poll_time": args.veo_max_poll_time,
            },
        )
        veo_provider = ProviderRegistry.create("veo", provider_config)

        from video_gen.tools.veo import build_veo_payload, concatenate_clips

        veo_payload = build_veo_payload(
            topic=args.topic,
            duration_sec=args.duration_sec,
            final_context=result.final_context,
            aspect_ratio=args.veo_aspect_ratio,
        )

        scenes = veo_payload.get("scenes") or []
        if not scenes:
            raise ValueError("No scenes found for Veo generation. Check script/image outputs.")

        veo_dir = os.path.join(result.run_dir, "07_veo") if result.run_dir else "output"
        os.makedirs(veo_dir, exist_ok=True)
        with open(os.path.join(veo_dir, "veo_payload.json"), "w", encoding="utf-8") as handle:
            json.dump(veo_payload, handle, indent=2, default=str)

        veo_multi = await veo_provider.generate_multi_clip(
            scenes=scenes,
            aspect_ratio=veo_payload["aspect_ratio"],
            output_dir=veo_dir,
        )

        clip_paths: list[str] = []
        for clip in veo_multi.get("clips", []):
            videos = clip.get("videos", [])
            if videos:
                clip_paths.append(videos[0].get("filepath"))

        if not clip_paths:
            raise ValueError("No clip files generated by Veo.")

        final_video_path = concatenate_clips(clip_paths, output_path=os.path.join(veo_dir, "final_video.mp4"))

        veo_data = {
            "request_payload": veo_payload,
            "clips": clip_paths,
            "final_video": final_video_path,
            "video_count": len(clip_paths),
        }

    kling_data: dict[str, Any] | None = None

    if args.video_provider == "kling":
        kling_api_key = args.kling_api_key or os.getenv("KLING_API_KEY", "")
        if not kling_api_key.strip():
            raise ValueError("Missing Kling API key. Set KLING_API_KEY or pass --kling-api-key.")

        provider_config = ProviderConfig(
            api_key=kling_api_key,
            model=args.kling_model,
            base_url=args.kling_base_url,
            extra_options={
                "poll_interval": args.kling_poll_interval,
                "max_poll_time": args.kling_max_poll_time,
            },
        )
        kling_provider = ProviderRegistry.create("kling", provider_config)

        clip_specs = (result.final_context.get("clip_generator") or {}).get("result", {}).get("clips", [])
        if not clip_specs:
            raise ValueError("No clip specs from clip_generator. Check pipeline outputs.")

        kling_scenes = []
        for spec in clip_specs:
            kling_scenes.append({
                "prompt": spec.get("motion_prompt", ""),
                "motion_prompt": spec.get("motion_prompt", ""),
                "start_frame_url": spec.get("start_frame_prompt", ""),
                "end_frame_url": spec.get("end_frame_prompt", ""),
                "duration_seconds": int(spec.get("duration_sec", 5)),
                "aspect_ratio": spec.get("aspect_ratio", "16:9"),
                "negative_prompt": spec.get("negative_prompt", ""),
                "mode": "pro" if "pro" in args.kling_model else "std",
            })

        kling_dir = os.path.join(result.run_dir, "kling") if result.run_dir else "output"
        os.makedirs(kling_dir, exist_ok=True)
        with open(os.path.join(kling_dir, "kling_scenes.json"), "w", encoding="utf-8") as handle:
            json.dump(kling_scenes, handle, indent=2, default=str)

        kling_multi = await kling_provider.generate_multi_clip(
            scenes=kling_scenes,
            output_dir=kling_dir,
        )

        clip_paths: list[str] = []
        for clip in kling_multi.get("clips", []):
            videos = clip.get("videos", [])
            if videos:
                clip_paths.append(videos[0].get("filepath"))

        kling_data = {
            "scenes": len(kling_scenes),
            "clips_generated": len(clip_paths),
            "clip_paths": clip_paths,
            "output_dir": kling_dir,
        }

    output = {
        "pipeline_name": result.pipeline_name,
        "steps_executed": [o.agent_name for o in result.outputs],
        "models_used": {a.config.name: a.config.model for a in _get_pipeline_agents(pipeline)},
        "final_context_keys": sorted(result.final_context.keys()),
        "video_provider": args.video_provider,
    }
    if seedance_data is not None:
        output["seedance"] = seedance_data
    if veo_data is not None:
        output["veo"] = veo_data
    if kling_data is not None:
        output["kling"] = kling_data
    if result.run_dir:
        logging.getLogger(__name__).info(f"📁 All outputs saved to: {result.run_dir}")

    if args.ui:
        output_by_agent = {item.agent_name: item for item in result.outputs}
        tasks: list[dict[str, Any]] = []
        for agent in _get_pipeline_agents(pipeline):
            agent_name = agent.config.name
            output_item = output_by_agent.get(agent_name)
            agent_result = None
            if output_item is not None:
                agent_result = output_item.result.model_dump() if hasattr(output_item.result, "model_dump") else output_item.result
            tasks.append(
                {
                    "title": _agent_label(agent_name),
                    "assigned": f"{agent_name} ({agent.config.model})",
                    "status": "done" if output_item is not None else "pending",
                    "task_text": args.topic,
                    "output_json": json.dumps(agent_result, indent=2, default=str) if agent_result is not None else "",
                }
            )

        html = _build_clean_task_ui_html(
            topic=args.topic,
            duration_sec=args.duration_sec,
            pipeline_name=result.pipeline_name,
            tasks=tasks,
        )
        ui_output_path = os.path.abspath(args.ui_output)
        os.makedirs(os.path.dirname(ui_output_path), exist_ok=True)
        with open(ui_output_path, "w", encoding="utf-8") as handle:
            handle.write(html)

        if not args.no_browser:
            webbrowser.open(f"file://{ui_output_path}")

        output["ui"] = {
            "path": ui_output_path,
            "tasks": len(tasks),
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

    parser.add_argument(
        "--model",
        action="append",
        default=[],
        help="Override agent model as key=value. Repeat flag for multiple overrides.",
    )
    parser.add_argument("--topic-model", default="", help="Model override for topic_researcher.")
    parser.add_argument("--social-model", default="", help="Model override for social_researcher.")
    parser.add_argument("--script-model", default="", help="Model override for script_writer.")
    parser.add_argument("--tts-model", default="", help="Model override for tts_agent.")
    parser.add_argument("--image-model", default="", help="Model override for image_generator.")
    parser.add_argument("--assembly-model", default="", help="Model override for video_assembler.")

    parser.add_argument(
        "--provider",
        choices=["google"],
        default="google",
        help="LLM provider for text generation.",
    )
    parser.add_argument("--api-key", default="", help="Google API key (overrides GOOGLE_API_KEY env).")

    parser.add_argument(
        "--video-provider",
        choices=["none", "seedance", "veo", "kling"],
        default="none",
        help="Video generation backend after planning pipeline.",
    )
    parser.add_argument(
        "--ui",
        action="store_true",
        help="Write a clean Jira-style task dashboard HTML and open it.",
    )
    parser.add_argument(
        "--ui-output",
        default="output/tasks-ui.html",
        help="Path to write the generated task dashboard HTML.",
    )
    parser.add_argument(
        "--no-browser",
        action="store_true",
        help="Do not auto-open the generated UI in your browser.",
    )

    parser.add_argument("--seedance-api-key", default="", help="Seedance API key (or SEEDANCE_API_KEY env).")
    parser.add_argument(
        "--seedance-base-url",
        default=os.getenv("SEEDANCE_BASE_URL", "https://api.seedance.ai"),
        help="Seedance API base URL.",
    )
    parser.add_argument(
        "--seedance-submit-path",
        default=os.getenv("SEEDANCE_SUBMIT_PATH", "/v1/videos"),
        help="Seedance submission endpoint path.",
    )
    parser.add_argument(
        "--seedance-timeout-sec",
        type=float,
        default=60.0,
        help="Seedance request timeout in seconds.",
    )

    parser.add_argument("--veo-api-key", default="", help="Google/Veo API key (or VEO_API_KEY env).")
    parser.add_argument(
        "--veo-model",
        default="veo-2.0-generate-001",
        help="Veo model to use for video generation.",
    )
    parser.add_argument(
        "--veo-aspect-ratio",
        choices=["16:9", "9:16"],
        default="16:9",
        help="Video aspect ratio.",
    )
    parser.add_argument(
        "--veo-poll-interval",
        type=float,
        default=10.0,
        help="Seconds between polling for video completion.",
    )
    parser.add_argument(
        "--veo-max-poll-time",
        type=float,
        default=600.0,
        help="Maximum seconds to wait for video generation.",
    )

    parser.add_argument("--kling-api-key", default="", help="Kling API key (or KLING_API_KEY env).")
    parser.add_argument(
        "--kling-base-url",
        default=os.getenv("KLING_BASE_URL", "https://api.klingai.com"),
        help="Kling API base URL.",
    )
    parser.add_argument(
        "--kling-model",
        default="kling-v3-pro",
        help="Kling model for video generation (kling-v3-std, kling-v3-pro).",
    )
    parser.add_argument(
        "--kling-poll-interval",
        type=float,
        default=10.0,
        help="Seconds between polling for Kling task completion.",
    )
    parser.add_argument(
        "--kling-max-poll-time",
        type=float,
        default=600.0,
        help="Maximum seconds to wait for Kling video generation.",
    )

    parser.add_argument(
        "--verbose",
        "-v",
        action="store_true",
        help="Enable verbose logging (debug level).",
    )
    parser.add_argument(
        "--quiet",
        "-q",
        action="store_true",
        help="Suppress non-error logs.",
    )

    return parser


def main(argv: list[str] | None = None) -> int:
    load_dotenv()

    if argv is None:
        argv = sys.argv[1:]

    parser = build_parser()
    args = parser.parse_args(argv)

    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)
        logging.getLogger("video_gen").setLevel(logging.DEBUG)
    elif args.quiet:
        logging.getLogger().setLevel(logging.ERROR)
        logging.getLogger("video_gen").setLevel(logging.ERROR)

    try:
        return asyncio.run(_run(args))
    except Exception as exc:
        print(f"video-gen failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
def _compute_veo_clip_plan(duration_sec: int, max_clips: int = 3) -> list[int]:
    if duration_sec < 5:
        raise ValueError("Veo duration must be at least 5 seconds.")
    if duration_sec > max_clips * 8:
        raise ValueError(f"Veo duration exceeds max {max_clips * 8} seconds for {max_clips} clips.")

    candidates = [8, 6, 5]
    best: list[int] | None = None
    for clip_count in range(1, max_clips + 1):
        if clip_count == 1:
            combos = [[c] for c in candidates]
        elif clip_count == 2:
            combos = [[a, b] for a in candidates for b in candidates]
        else:
            combos = [[a, b, c] for a in candidates for b in candidates for c in candidates]

        for combo in combos:
            if sum(combo) == duration_sec:
                sorted_combo = sorted(combo, reverse=True)
                if best is None or len(sorted_combo) < len(best) or sorted_combo > best:
                    best = sorted_combo
        if best is not None:
            break

    if best is None:
        raise ValueError(
            f"Unable to match {duration_sec}s with {max_clips} clips of 5/6/8 seconds."
        )
    return best
