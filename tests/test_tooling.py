from __future__ import annotations

from typing import Literal

import pytest

from video_gen.core.errors import ToolSchemaError
from video_gen.core.tool import _extract_json_schema_from_signature, tool, validate_tool_arguments, validate_tool_result


class ToolHost:
    @tool(description="sum two numbers")
    def add(self, a: int, b: int) -> int:
        return a + b


@tool()
def classify(kind: Literal["news", "sports"]) -> str:
    return kind


@tool()
def unsupported(payload: set[str]) -> str:
    return ",".join(sorted(payload))


def test_extract_json_schema_from_signature() -> None:
    host = ToolHost()
    schema = _extract_json_schema_from_signature(host.add)
    assert schema["type"] == "object"
    assert schema["required"] == ["a", "b"]
    assert schema["properties"]["a"]["type"] == "integer"


def test_validate_tool_arguments_and_result() -> None:
    host = ToolHost()
    args = validate_tool_arguments(host.add, {"a": 2, "b": 3})
    assert args == {"a": 2, "b": 3}
    value = validate_tool_result(host.add, 5)
    assert value == 5


def test_literal_schema_supported() -> None:
    schema = _extract_json_schema_from_signature(classify)
    assert schema["properties"]["kind"]["enum"] == ["news", "sports"]


def test_unsupported_annotation_raises() -> None:
    with pytest.raises(ToolSchemaError):
        _extract_json_schema_from_signature(unsupported)
