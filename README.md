# video-gen

Core multi-agent pipeline framework for automated video generation.

## What is implemented

- Multi-agent execution runtime with tool-calling and MCP support.
- LLM runtime uses official provider SDKs directly (`openai` + `anthropic`) instead of a unified proxy wrapper.
- Concrete agents for:
  - Topic research
  - Social trend research
  - Script writing
  - TTS planning
  - Image prompt generation
  - Final video assembly planning
- Full pipeline factory: `build_short_video_pipeline()`.
- Product-layer services for:
  - Provider account linking (`openai`, `anthropic`)
  - OAuth session scaffolding
  - App subscription plans and quota checks

## Provider account linking

This repo supports two auth modes per provider:

- `api_key`
- `oauth_subscription`

CLI defaults to `oauth_subscription` mode for both OpenAI and Anthropic and accepts:

- `OPENAI_OAUTH_SUBSCRIPTION_TOKEN`
- `ANTHROPIC_OAUTH_SUBSCRIPTION_TOKEN`

You can switch a provider back to API keys with `--openai-auth-mode api_key` / `--anthropic-auth-mode api_key`.

## Quick usage

```python
from video_gen.pipelines import build_short_video_pipeline
from video_gen.product import AccountLinkingService, Provider, SubscriptionService

linking = AccountLinkingService()
sub = SubscriptionService()

linking.connect_with_api_key("user-123", Provider.OPENAI, "sk-...")
linking.connect_with_api_key("user-123", Provider.ANTHROPIC, "sk-ant-...")
sub.validate_video_request("user-123", desired_duration_sec=60)

pipeline = build_short_video_pipeline()
```

## Direct CLI command

After install (`pip install -e '.[dev]'`), run:

Interactive terminal UI (recommended):

```bash
video-gen ui
```

This walks you through user id, topic, auth mode, subscription plan, per-agent model selection, and Seedance settings.

```bash
video-gen \
  --user-id user-123 \
  --topic "Make a 60s video about AI agents" \
  --plan pro \
  --duration-sec 60 \
  --openai-oauth-subscription-token "openai-oauth-sub-..." \
  --anthropic-oauth-subscription-token "anthropic-oauth-sub-..." \
  --seedance-api-key "seedance-..."
```

You can also pass keys via environment variables:

```bash
export OPENAI_OAUTH_SUBSCRIPTION_TOKEN="openai-oauth-sub-..."
export ANTHROPIC_OAUTH_SUBSCRIPTION_TOKEN="anthropic-oauth-sub-..."
video-gen --user-id user-123 --topic "AI agents" --plan pro
```

Optional model overrides:

```bash
video-gen \
  --user-id user-123 \
  --topic "AI agents" \
  --topic-model openai/gpt-4.1 \
  --social-model anthropic/claude-sonnet-4-20250514 \
  --script-model openai/gpt-4.1 \
  --tts-model openai/gpt-4.1-mini \
  --image-model openai/gpt-4.1-mini \
  --assembly-model anthropic/claude-sonnet-4-20250514 \
  --model script_writer=anthropic/claude-sonnet-4-20250514 \
  --model topic_researcher=openai/gpt-4.1
```

Seedance is the default video provider. To disable external video submit and only run planning agents:

```bash
video-gen --user-id user-123 --topic "AI agents" --video-provider none
```

Seedance endpoint can be customized if your account uses a different base URL/path:

```bash
video-gen \
  --user-id user-123 \
  --topic "AI agents" \
  --seedance-api-key "seedance-..." \
  --seedance-base-url "https://api.seedance.ai" \
  --seedance-submit-path "/v1/videos"
```

## OAuth authorize first (Actions setup)

Run a local OAuth server:

```bash
video-gen oauth-server \
  --client-id "your-client-id" \
  --client-secret "your-client-secret" \
  --host 127.0.0.1 \
  --port 8787
```

Use these values in GPT Actions OAuth config:

- Authorization URL: `http://127.0.0.1:8787/oauth/authorize`
- Token URL: `http://127.0.0.1:8787/oauth/token`

Callback URL allowed in your OAuth app:

- `https://chat.openai.com/aip/{g-YOUR-GPT-ID}/oauth/callback`
- `https://chatgpt.com/aip/{g-YOUR-GPT-ID}/oauth/callback`

This server enforces `state` and supports authorization-code exchange payload shape used by Actions.
