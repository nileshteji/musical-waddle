"""Google GenAI text provider (for Gemini models)."""
from typing import Any, Dict, List, Optional
from google import genai
from google.genai import types
from .base import TextProvider
from ..base import ProviderConfig


class GoogleGenAIProvider(TextProvider):
    """Google GenAI provider for Gemini text models."""
    
    def __init__(self, config: ProviderConfig):
        super().__init__(config)
        self.client = genai.Client(api_key=config.api_key)

    def _build_tools(self, tools: Optional[List[Dict[str, Any]]]) -> Optional[List[types.Tool]]:
        enable_search = bool(self.config.extra_options.get("google_search")) if self.config.extra_options else False
        gemini_tools: List[types.Tool] = []
        function_declarations: List[types.FunctionDeclaration] = []

        if tools:
            for tool in tools:
                if tool.get("type") != "function":
                    continue
                function = tool.get("function", {})
                name = function.get("name")
                parameters = function.get("parameters")
                if not name or not parameters:
                    continue
                function_declarations.append(
                    types.FunctionDeclaration(
                        name=name,
                        description=function.get("description"),
                        parameters_json_schema=parameters,
                    )
                )

        if enable_search:
            google_search_cls = getattr(types, "GoogleSearch", None)
            if google_search_cls is not None:
                gemini_tools.append(types.Tool(google_search=google_search_cls()))

        if function_declarations:
            gemini_tools.append(types.Tool(function_declarations=function_declarations))

        return gemini_tools or None
    
    def validate_config(self) -> bool:
        return bool(self.config.api_key and self.config.model)
    
    async def health_check(self) -> bool:
        try:
            # Try a simple request
            self.client.models.list()
            return True
        except Exception:
            return False
    
    def format_messages(self, messages: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Format messages for Gemini API."""
        formatted = []
        for msg in messages:
            role = msg.get("role", "user")
            content = msg.get("content", "")
            
            # Map standard roles to Gemini roles
            if role == "system":
                # Gemini uses system_instruction separately, but we'll include it in messages
                formatted.append({"role": "user", "parts": [{"text": f"System: {content}"}]})
            elif role == "assistant":
                formatted.append({"role": "model", "parts": [{"text": content}]})
            else:  # user or tool
                formatted.append({"role": "user", "parts": [{"text": content}]})
        
        return formatted
    
    async def complete(
        self,
        messages: List[Dict[str, Any]],
        tools: Optional[List[Dict[str, Any]]] = None,
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
        response_format: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Send completion request to Gemini."""
        
        # Build contents
        contents = []
        system_instruction = None
        
        for msg in messages:
            role = msg.get("role", "user")
            content = msg.get("content", "")
            
            if role == "system":
                system_instruction = content
            elif role == "assistant":
                contents.append(types.Content(
                    role="model",
                    parts=[types.Part.from_text(text=content)]
                ))
            else:
                contents.append(types.Content(
                    role="user",
                    parts=[types.Part.from_text(text=content)]
                ))
        
        # Build config
        config_params = types.GenerateContentConfig(
            temperature=temperature,
        )
        
        if max_tokens:
            config_params.max_output_tokens = max_tokens
        
        if system_instruction:
            config_params.system_instruction = system_instruction
        
        # Handle response format (JSON mode)
        tools_payload = self._build_tools(tools)
        if tools_payload:
            config_params.tools = tools_payload
        elif response_format and response_format.get("type") == "json_object":
            config_params.response_mime_type = "application/json"
        
        # Make request
        response = self.client.models.generate_content(
            model=self.config.model,
            contents=contents,
            config=config_params
        )
        
        # Parse response
        content = ""
        if response.candidates and response.candidates[0].content:
            content = response.candidates[0].content.parts[0].text
        
        # Check for tool calls
        tool_calls = []
        if response.candidates and response.candidates[0].content:
            for part in response.candidates[0].content.parts:
                if hasattr(part, 'function_call') and part.function_call:
                    tool_calls.append({
                        "id": part.function_call.name,
                        "name": part.function_call.name,
                        "arguments": dict(part.function_call.args) if part.function_call.args else {}
                    })
        
        return {
            "content": content,
            "tool_calls": tool_calls if tool_calls else None,
            "usage": {
                "prompt_tokens": response.usage_metadata.prompt_token_count if response.usage_metadata else 0,
                "completion_tokens": response.usage_metadata.candidates_token_count if response.usage_metadata else 0,
                "total_tokens": (response.usage_metadata.prompt_token_count + response.usage_metadata.candidates_token_count) if response.usage_metadata else 0
            }
        }
