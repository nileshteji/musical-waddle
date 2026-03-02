"""LLM client using provider registry."""
import logging
from typing import Any, Dict, List, Optional
from .config import AgentConfig
from .models import LLMResponse, Message, Role, ToolCall
from .tool import ToolDefinition
from ..providers import ProviderRegistry, ProviderConfig

logger = logging.getLogger(__name__)


class LLMClient:
    """LLM client that routes to providers via registry."""
    
    def __init__(self, timeout: float = 60.0, retry_count: int = 2):
        self.timeout = timeout
        self.retry_count = retry_count
    
    async def complete(
        self,
        messages: List[Message],
        config: AgentConfig,
        tools: Optional[List[ToolDefinition]] = None,
        response_format: Optional[Dict[str, Any]] = None
    ) -> LLMResponse:
        """Complete using configured provider."""
        
        # Get provider from config or default to google
        provider_name = config.provider_options.get("provider", "google")
        api_key = config.provider_options.get("api_key")
        
        logger.info(f"   🔗 Using provider: {provider_name}")
        logger.info(f"   🧠 Model: {config.model}")
        logger.info(f"   🌡️  Temperature: {config.temperature}")
        logger.info(f"   📏 Max tokens: {config.max_tokens}")
        logger.info(f"   💬 Messages: {len(messages)}")
        
        if not api_key:
            raise ValueError(f"No API key configured for provider '{provider_name}'")
        
        # Create provider config
        provider_config = ProviderConfig(
            api_key=api_key,
            model=config.model,
            timeout=config.timeout,
            extra_options=config.provider_options
        )
        
        # Get provider
        provider = ProviderRegistry.create(provider_name, provider_config)
        
        # Convert messages to dicts
        message_dicts = self._messages_to_dicts(messages)
        
        # Convert tools if provided
        tools_list = None
        if tools:
            tools_list = [tool.to_openai_schema() for tool in tools]
            logger.info(f"   🛠️  Tools passed to LLM: {len(tools)}")
        
        # Make request with retry
        attempts = max(1, config.retry_count + 1)
        last_error = None
        
        logger.info(f"   ⏳ Sending request to {provider_name} (max {attempts} attempts)...")
        
        for attempt in range(attempts):
            try:
                result = await provider.complete(
                    messages=message_dicts,
                    tools=tools_list,
                    temperature=config.temperature,
                    max_tokens=config.max_tokens,
                    response_format=response_format
                )
                
                # Convert result to LLMResponse
                tool_calls = []
                if result.get("tool_calls"):
                    for tc in result["tool_calls"]:
                        tool_calls.append(ToolCall(
                            id=tc.get("id", ""),
                            name=tc.get("name", ""),
                            arguments=tc.get("arguments", {})
                        ))
                
                content_preview = result.get("content", "")[:150]
                logger.info(f"   📥 Response received (attempt {attempt + 1})")
                logger.info(f"   📝 Content preview: {content_preview}...")
                
                if result.get("usage"):
                    usage = result["usage"]
                    logger.info(f"   📊 Tokens - Prompt: {usage.get('prompt_tokens', 'N/A')}, Completion: {usage.get('completion_tokens', 'N/A')}, Total: {usage.get('total_tokens', 'N/A')}")
                
                return LLMResponse(
                    content=result.get("content", ""),
                    tool_calls=tool_calls,
                    usage=result.get("usage"),
                    thinking=result.get("thinking")
                )
                
            except Exception as e:
                last_error = e
                logger.warning(f"   ⚠️  Attempt {attempt + 1} failed: {str(e)[:100]}")
                continue
        
        logger.error(f"   ❌ All {attempts} attempts failed")
        raise RuntimeError(f"LLM completion failed after {attempts} attempts: {last_error}")
    
    def _messages_to_dicts(self, messages: List[Message]) -> List[Dict[str, Any]]:
        """Convert Message objects to dicts."""
        return [
            {
                "role": msg.role.value,
                "content": msg.content,
                "tool_calls": msg.tool_calls,
                "tool_call_id": msg.tool_call_id
            }
            for msg in messages
        ]
