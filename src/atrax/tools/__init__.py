from collections.abc import Callable, Sequence
from dataclasses import dataclass

from anthropic.types import ToolParam, ToolResultBlockParam, ToolUseBlock
from pydantic import BaseModel, ValidationError


class ToolError(Exception):
    pass


@dataclass(frozen=True)
class Tool[InputT: BaseModel]:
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
        tool_input = tool.input_model.model_validate(block.input)
    except ValidationError as error:
        return _error_result(block, f"{tool.name} got invalid input: {error}")
    try:
        content = tool.run(tool_input)
    except ToolError as error:
        return _error_result(block, str(error))
    except Exception as error:
        return _error_result(block, f"{tool.name} failed: {type(error).__name__}: {error}")
    return {"type": "tool_result", "tool_use_id": block.id, "content": content}


def _error_result(block: ToolUseBlock, content: str) -> ToolResultBlockParam:
    return {"type": "tool_result", "tool_use_id": block.id, "content": content, "is_error": True}
