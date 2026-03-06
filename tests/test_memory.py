"""Unit tests for the CreatorMemory wrapper (Mem0 Platform API)."""

from __future__ import annotations

from typing import Any
from unittest.mock import MagicMock, patch

import pytest

from video_gen.memory import CreatorMemory, _resolve_mem0_api_key


class TestResolveApiKey:
    def test_explicit_key_takes_priority(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("MEM0_API_KEY", "env-key")
        assert _resolve_mem0_api_key("explicit-key") == "explicit-key"

    def test_falls_back_to_env(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("MEM0_API_KEY", "env-key")
        assert _resolve_mem0_api_key(None) == "env-key"

    def test_returns_empty_when_unset(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.delenv("MEM0_API_KEY", raising=False)
        assert _resolve_mem0_api_key(None) == ""


class TestCreatorMemoryInit:
    @patch("mem0.MemoryClient")
    def test_init_success_with_api_key(self, mock_client_cls: MagicMock) -> None:
        mock_client_cls.return_value = MagicMock()
        mem = CreatorMemory(api_key="m0-test-key")
        assert mem.available is True
        mock_client_cls.assert_called_once_with(api_key="m0-test-key")

    def test_init_disabled_without_api_key(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.delenv("MEM0_API_KEY", raising=False)
        mem = CreatorMemory()
        assert mem.available is False

    def test_init_graceful_when_mem0_missing(self) -> None:
        with patch.dict("sys.modules", {"mem0": None}):
            mem = CreatorMemory(api_key="some-key")
            assert mem.available is False


class TestCreatorMemorySearch:
    def _make_memory(self, search_return: Any) -> CreatorMemory:
        mock_client = MagicMock()
        mock_client.search.return_value = search_return
        mem = CreatorMemory.__new__(CreatorMemory)
        mem._client = mock_client
        return mem

    def test_search_returns_formatted_memories(self) -> None:
        mem = self._make_memory({"results": [
            {"memory": "prefers fast-paced editing"},
            {"memory": "targets YouTube Shorts"},
        ]})
        result = mem.search("AI topic", user_id="alice")
        assert "prefers fast-paced editing" in result
        assert "targets YouTube Shorts" in result
        assert result.startswith("- ")

    def test_search_returns_empty_on_no_results(self) -> None:
        mem = self._make_memory({"results": []})
        assert mem.search("AI topic", user_id="alice") == ""

    def test_search_handles_list_format(self) -> None:
        mem = self._make_memory([
            {"memory": "likes dark visuals"},
        ])
        result = mem.search("test", user_id="bob")
        assert "likes dark visuals" in result

    def test_search_returns_empty_when_unavailable(self) -> None:
        mem = CreatorMemory.__new__(CreatorMemory)
        mem._client = None
        assert mem.search("query", user_id="u1") == ""

    def test_search_handles_exception_gracefully(self) -> None:
        mock_client = MagicMock()
        mock_client.search.side_effect = RuntimeError("connection failed")
        mem = CreatorMemory.__new__(CreatorMemory)
        mem._client = mock_client
        assert mem.search("query", user_id="u1") == ""


class TestCreatorMemorySave:
    def test_save_interaction_calls_add(self) -> None:
        mock_client = MagicMock()
        mem = CreatorMemory.__new__(CreatorMemory)
        mem._client = mock_client

        context: dict[str, Any] = {
            "script_writer": {
                "result": {
                    "title": "AI in Healthcare",
                    "sections": [{"heading": "Intro"}, {"heading": "Benefits"}],
                },
            },
            "social_researcher": {
                "result": {
                    "insights": [{"platform": "YouTube"}, {"platform": "TikTok"}],
                },
            },
        }
        mem.save_interaction(user_id="alice", topic="AI in Healthcare", final_context=context)

        mock_client.add.assert_called_once()
        call_args = mock_client.add.call_args
        messages = call_args[0][0]
        assert len(messages) == 2
        assert messages[0]["role"] == "user"
        assert "AI in Healthcare" in messages[1]["content"]
        assert "Intro" in messages[1]["content"]
        assert "YouTube" in messages[1]["content"]
        assert call_args[1]["user_id"] == "alice"

    def test_save_skipped_when_unavailable(self) -> None:
        mem = CreatorMemory.__new__(CreatorMemory)
        mem._client = None
        mem.save_interaction(user_id="u1", topic="test", final_context={})

    def test_save_handles_exception_gracefully(self) -> None:
        mock_client = MagicMock()
        mock_client.add.side_effect = RuntimeError("write failed")
        mem = CreatorMemory.__new__(CreatorMemory)
        mem._client = mock_client
        mem.save_interaction(user_id="u1", topic="test", final_context={})

    def test_save_with_empty_context(self) -> None:
        mock_client = MagicMock()
        mem = CreatorMemory.__new__(CreatorMemory)
        mem._client = mock_client
        mem.save_interaction(user_id="alice", topic="test topic", final_context={})
        mock_client.add.assert_called_once()
        messages = mock_client.add.call_args[0][0]
        assert "test topic" in messages[1]["content"]
