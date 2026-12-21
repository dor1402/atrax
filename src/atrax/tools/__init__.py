from collections.abc import Callable, Sequence
from dataclasses import dataclass

from anthropic.types import ToolParam, ToolResultBlockParam, ToolUseBlock


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    input_schema: dict[str, object]
    run: Callable[[dict[str, object]], str]


def tool_param(tool: Tool) -> ToolParam:
    return {"name": tool.name, "description": tool.description, "input_schema": tool.input_schema}


def run_tools(blocks: Sequence[ToolUseBlock], tools: Sequence[Tool]) -> list[ToolResultBlockParam]:
    by_name = {tool.name: tool for tool in tools}
    return [_run_tool(block, by_name.get(block.name)) for block in blocks]


def _run_tool(block: ToolUseBlock, tool: Tool | None) -> ToolResultBlockParam:
    if tool is None:
        return {
            "type": "tool_result",
            "tool_use_id": block.id,
            "content": f"Unknown tool: {block.name}",
            "is_error": True,
        }
    return {"type": "tool_result", "tool_use_id": block.id, "content": tool.run(block.input)}
