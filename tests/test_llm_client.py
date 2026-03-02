"""Tests for LLM client and providers."""
from __future__ import annotations
import json
from unittest.mock import MagicMock, patch
import pytest
from video_gen.core.llm import LLMClient
from video_gen.providers import ProviderRegistry, ProviderConfig
from video_gen.providers.text.google_genai import GoogleGenAIProvider
from video_gen.core.models import Message, Role, ToolCall


class TestGoogleGenAIProvider:
    """Test Google GenAI provider directly."""

    def test_provider_creation(self) -> None:
        config = ProviderConfig(api_key="test_key", model="gemini-2.0-flash-exp")
        provider = GoogleGenAIProvider(config)
        assert provider.config.api_key == "test_key"
        assert provider.config.model == "gemini-2.0-flash-exp"

    def test_validate_config_valid(self) -> None:
        config = ProviderConfig(api_key="test_key", model="gemini-2.0-flash-exp")
        provider = GoogleGenAIProvider(config)
        assert provider.validate_config() is True


class TestProviderRegistry:
    """Test provider registry."""

    def test_registry_has_google(self) -> None:
        """Test that Google provider is registered."""
        provider_class = ProviderRegistry.get("google")
        assert provider_class == GoogleGenAIProvider

    def test_registry_creates_provider_instance(self) -> None:
        """Test that registry can create provider instances."""
        config = ProviderConfig(api_key="test_key", model="gemini-2.0-flash-exp")
        provider = ProviderRegistry.create("google", config)
        assert isinstance(provider, GoogleGenAIProvider)
        assert provider.config.api_key == "test_key"

    def test_registry_lists_providers(self) -> None:
        """Test that providers are listed."""
        providers = ProviderRegistry.list_providers()
        assert "google" in providers
        assert "veo" in providers

    def test_registry_unknown_provider_returns_none(self) -> None:
        """Test that unknown provider returns None."""
        result = ProviderRegistry.get("unknown_provider")
        assert result is None
    
    def test_registry_create_unknown_provider_raises_error(self) -> None:
        """Test that creating unknown provider raises ValueError."""
        from video_gen.providers import ProviderConfig
        config = ProviderConfig(api_key="test", model="test")
        with pytest.raises(ValueError) as exc_info:
            ProviderRegistry.create("unknown_provider", config)
        assert "Unknown provider" in str(exc_info.value)


class TestLLMClient:
    """Test LLM client with provider registry."""

    @pytest.mark.asyncio
    async def test_llm_client_uses_provider_from_config(self) -> None:
        """Test that LLMClient uses the provider specified in config."""
        client = LLMClient()
        
        # Create a mock config that specifies google provider
        from video_gen.core.config import AgentConfig
        config = AgentConfig(
            name="test",
            model="gemini-2.0-flash-exp",
            provider_options={"provider": "google", "api_key": "test_key"}
        )
        
        # Mock the provider's complete method
        with patch.object(GoogleGenAIProvider, 'complete') as mock_complete:
            mock_complete.return_value = {
                "content": "Test response",
                "tool_calls": None,
                "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}
            }
            
            messages = [Message(role=Role.USER, content="Hello")]
            result = await client.complete(messages=messages, config=config)
            
            assert result.content == "Test response"
            mock_complete.assert_called_once()
