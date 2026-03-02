"""Tool decorator, schema extraction, and runtime argument/result validation."""

from __future__ import annotations

import inspect
import json
from functools import lru_cache
from typing import Any, Callable, Literal, get_args, get_origin, get_type_hints

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, ValidationError, create_model

from .errors import ToolSchemaError
from .models import ToolSource


class ToolDefinition(BaseModel):
    name: str
    description: str
    parameters: dict[str, Any]
    source: ToolSource
    server_name: str | None = None
    handler_name: str | None = None

    def to_openai_schema(self) -> dict[str, Any]:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            },
        }


def tool(name: str | None = None, description: str | None = None) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
        setattr(
            func,
            "__tool_meta__",
            {
                "name": name or func.__name__,
                "description": description,
            },
        )
        return func

    return decorator


def _schema_for_annotation(annotation: Any) -> dict[str, Any]:
    if annotation is inspect._empty or annotation is Any:
        return {}

    origin = get_origin(annotation)
    args = get_args(annotation)

    if annotation is str:
        return {"type": "string"}
    if annotation is int:
        return {"type": "integer"}
    if annotation is float:
        return {"type": "number"}
    if annotation is bool:
        return {"type": "boolean"}
    if annotation in (dict, dict[str, Any]):
        return {"type": "object"}

    if origin is list:
        item_schema = _schema_for_annotation(args[0]) if args else {}
        return {"type": "array", "items": item_schema}

    if origin is Literal:
        values = list(args)
        if not values:
            raise ToolSchemaError("Literal must declare at least one value")
        base = type(values[0])
        json_type = "string"
        if base is int:
            json_type = "integer"
        elif base is float:
            json_type = "number"
        elif base is bool:
            json_type = "boolean"
        return {"type": json_type, "enum": values}

    if origin is dict:
        return {"type": "object"}

    if origin is tuple:
        return {
            "type": "array",
            "prefixItems": [_schema_for_annotation(arg) for arg in args],
            "minItems": len(args),
            "maxItems": len(args),
        }

    if origin is None:
        return {}

    if origin is not None and type(None) in args:
        non_none_args = [arg for arg in args if arg is not type(None)]
        if len(non_none_args) != 1:
            raise ToolSchemaError("Only Optional[T] unions are supported in tool signatures")
        base_schema = _schema_for_annotation(non_none_args[0])
        return {"anyOf": [base_schema, {"type": "null"}]}

    if inspect.isclass(annotation) and issubclass(annotation, BaseModel):
        return annotation.model_json_schema()

    raise ToolSchemaError(f"Unsupported annotation for tool schema: {annotation!r}")


def _extract_json_schema_from_signature(func: Callable[..., Any]) -> dict[str, Any]:
    signature = inspect.signature(func)
    hints = get_type_hints(func)
    properties: dict[str, Any] = {}
    required: list[str] = []

    for param_name, param in signature.parameters.items():
        if param_name in {"self", "cls"}:
            continue
        annotation = hints.get(param_name, param.annotation)
        prop_schema = _schema_for_annotation(annotation)
        if param.default is not inspect._empty:
            prop_schema["default"] = param.default
        properties[param_name] = prop_schema
        if param.default is inspect._empty:
            required.append(param_name)

    return {
        "type": "object",
        "properties": properties,
        "required": required,
        "additionalProperties": False,
    }


@lru_cache(maxsize=256)
def _argument_model_for_function(func: Callable[..., Any]) -> type[BaseModel]:
    signature = inspect.signature(func)
    hints = get_type_hints(func)
    fields: dict[str, tuple[Any, Any]] = {}

    for param_name, param in signature.parameters.items():
        if param_name in {"self", "cls"}:
            continue
        annotation = hints.get(param_name, Any)
        default = ... if param.default is inspect._empty else param.default
        fields[param_name] = (annotation, default)

    model_name = f"{func.__qualname__.replace('.', '_')}Args"
    return create_model(
        model_name,
        __config__=ConfigDict(extra="forbid"),
        **fields,
    )


@lru_cache(maxsize=256)
def _return_adapter_for_function(func: Callable[..., Any]) -> TypeAdapter[Any] | None:
    signature = inspect.signature(func)
    return_annotation = signature.return_annotation
    if return_annotation is inspect._empty or return_annotation is Any:
        return None
    return TypeAdapter(return_annotation)


def validate_tool_arguments(func: Callable[..., Any], arguments: dict[str, Any]) -> dict[str, Any]:
    model = _argument_model_for_function(func)
    try:
        validated = model.model_validate(arguments)
    except ValidationError as exc:
        raise ToolSchemaError(f"Invalid arguments for tool '{func.__name__}': {exc}") from exc
    return validated.model_dump()


def validate_tool_result(func: Callable[..., Any], result: Any) -> Any:
    adapter = _return_adapter_for_function(func)
    if adapter is None:
        return result
    try:
        return adapter.validate_python(result)
    except ValidationError as exc:
        raise ToolSchemaError(f"Invalid return value for tool '{func.__name__}': {exc}") from exc


def serialize_tool_output(payload: Any) -> str:
    if isinstance(payload, str):
        return payload
    if isinstance(payload, BaseModel):
        payload = payload.model_dump()
    try:
        return json.dumps(payload, default=str)
    except TypeError:
        return str(payload)


def infer_tool_description(func: Callable[..., Any], explicit_description: str | None) -> str:
    if explicit_description:
        return explicit_description
    doc = inspect.getdoc(func) or ""
    return doc.splitlines()[0] if doc else f"Tool method {func.__name__}"
