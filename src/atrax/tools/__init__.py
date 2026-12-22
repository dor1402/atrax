from collections.abc import Callable, Sequence
from dataclasses import dataclass

from anthropic.types import ToolParam, ToolResultBlockParam, ToolUseBlock
from pydantic import BaseModel, ConfigDict, ValidationError


class ToolError(Exception):
    pass


class ToolInput(BaseModel):
    model_config = ConfigDict(extra="forbid")


@dataclass(frozen=True)
class Tool[InputT: ToolInput]:
    name: str
    description: str
    input_model: type[InputT]
    run: Callable[[InputT], str]


def tool_param(tool: Tool) -> ToolParam:
    return {
        "name": tool.name,
        "description": tool.description,
        "input_schema": tool.input_model.model_json_schema(),
    }


def run_tools(blocks: Sequence[ToolUseBlock], tools: Sequence[Tool]) -> list[ToolResultBlockParam]:
    by_name = {tool.name: tool for tool in tools}
    return [_run_tool(block, by_name.get(block.name)) for block in blocks]


def _run_tool(block: ToolUseBlock, tool: Tool | None) -> ToolResultBlockParam:
    if tool is None:
        return _error_result(block, f"Unknown tool: {block.name}")
    try:
        content = tool.run(_checked_input(tool, block.input))
    except ToolError as error:
        return _error_result(block, str(error) or f"{tool.name} failed")
    except Exception as error:
        return _error_result(block, f"{tool.name} failed: {type(error).__name__}: {error}")
    return {"type": "tool_result", "tool_use_id": block.id, "content": content}


def _checked_input[InputT: ToolInput](tool: Tool[InputT], raw: object) -> InputT:
    try:
        return tool.input_model.model_validate(raw, extra="forbid")
    except ValidationError as error:
        raise ToolError(f"{tool.name} got invalid input: {error}") from error


def _error_result(block: ToolUseBlock, content: str) -> ToolResultBlockParam:
    return {"type": "tool_result", "tool_use_id": block.id, "content": content, "is_error": True}
