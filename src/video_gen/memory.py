"""Mem0 Platform API-powered creator memory for cross-run personalization."""

from __future__ import annotations

import logging
import os
from typing import Any

logger = logging.getLogger(__name__)


def _resolve_mem0_api_key(api_key: str | None = None) -> str:
    """Resolve the Mem0 API key from explicit arg or environment."""
    if api_key:
        return api_key
    return os.getenv("MEM0_API_KEY", "")


class CreatorMemory:
    """Wrapper around the Mem0 Platform ``MemoryClient`` for storing and
    retrieving creator preferences across pipeline runs.

    Uses the managed Mem0 cloud service so memories persist automatically
    between separate CLI invocations.  Requires a ``MEM0_API_KEY``.

    Initialization is best-effort: if mem0 is not installed, the API key is
    missing, or the client cannot connect, the instance still works but all
    operations return empty results.
    """

    def __init__(self, *, api_key: str | None = None) -> None:
        self._client: Any | None = None
        resolved_key = _resolve_mem0_api_key(api_key)
        if not resolved_key:
            logger.warning("MEM0_API_KEY not set — creator memory disabled")
            return
        try:
            from mem0 import MemoryClient  # noqa: WPS433

            self._client = MemoryClient(api_key=resolved_key)
            logger.info("Creator memory initialized (Mem0 Platform API)")
        except Exception as exc:
            logger.warning("Creator memory unavailable, running without personalization: %s", exc)

    @property
    def available(self) -> bool:
        return self._client is not None

    def search(self, query: str, *, user_id: str, limit: int = 10) -> str:
        """Return a serialized string of memories relevant to *query*.

        Returns an empty string when no memories are found or the client is
        unavailable so callers can safely inject the result into context.
        """
        if not self.available:
            return ""
        try:
            results = self._client.search(query, user_id=user_id, limit=limit)
            memories: list[dict[str, Any]] = (
                results.get("results", results) if isinstance(results, dict) else results
            )
            if not memories:
                return ""
            texts = [m.get("memory", "") if isinstance(m, dict) else str(m) for m in memories]
            texts = [t for t in texts if t]
            if not texts:
                return ""
            logger.info("Retrieved %d creator memories for user_id=%s", len(texts), user_id)
            return "\n".join(f"- {t}" for t in texts)
        except Exception as exc:
            logger.warning("Failed to retrieve creator memories: %s", exc)
            return ""

    def save_interaction(
        self,
        *,
        user_id: str,
        topic: str,
        final_context: dict[str, Any],
    ) -> None:
        """Persist a summary of the pipeline run so future runs can recall it."""
        if not self.available:
            return
        try:
            script_result = (final_context.get("script_writer") or {}).get("result", {})
            title = script_result.get("title", "")
            sections = script_result.get("sections", [])
            section_headings = [s.get("heading", "") for s in sections if isinstance(s, dict)]

            social_result = (final_context.get("social_researcher") or {}).get("result", {})
            platform_insights = social_result.get("insights", [])
            platforms = [
                p.get("platform", "") for p in platform_insights if isinstance(p, dict)
            ]

            summary_parts = [f"Created a video about: {topic}"]
            if title:
                summary_parts.append(f"Title: {title}")
            if section_headings:
                summary_parts.append(f"Sections: {', '.join(section_headings)}")
            if platforms:
                summary_parts.append(f"Target platforms: {', '.join(platforms)}")

            messages = [
                {"role": "user", "content": f"Generate a video about: {topic}"},
                {"role": "assistant", "content": ". ".join(summary_parts)},
            ]
            self._client.add(messages, user_id=user_id)
            logger.info("Saved interaction to creator memory for user_id=%s", user_id)
        except Exception as exc:
            logger.warning("Failed to save interaction to creator memory: %s", exc)
