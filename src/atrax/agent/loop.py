from collections.abc import Callable, Sequence
from dataclasses import dataclass
from enum import StrEnum

import anthropic
from anthropic.types import Message, MessageParam, ToolResultBlockParam, ToolUseBlock

from atrax.agent.settings import Settings
from atrax.tools import Tool, run_tools, tool_param


class EndReason(StrEnum):
    ANSWERED = "answered"
    TURN_CAP = "turn_cap"


@dataclass(frozen=True)
class PromptResult:
    reply: Message
    end: EndReason


def run_prompt(
    client: anthropic.Anthropic,
    messages: list[MessageParam],
    prompt: str,
    *,
    settings: Settings,
    system: str,
    tools: Sequence[Tool],
    on_turn: Callable[[Message], None],
    on_tool_result: Callable[[ToolUseBlock, ToolResultBlockParam], None],
) -> PromptResult:
    messages.append({"role": "user", "content": prompt})
    tool_kwargs = {"tools": [tool_param(tool) for tool in tools]} if tools else {}
    for _ in range(settings.max_turns):
        reply = client.messages.create(
            model=settings.model,
            max_tokens=settings.max_tokens,
            system=system,
            messages=messages,
            **tool_kwargs,
        )
        messages.append({"role": "assistant", "content": reply.content})
        on_turn(reply)
        blocks = [block for block in reply.content if block.type == "tool_use"]
        if reply.stop_reason != "tool_use":
            if blocks:
                messages.append({"role": "user", "content": cut_off_results(blocks)})
            return PromptResult(reply, EndReason.ANSWERED)
        results = run_tools(blocks, tools)
        messages.append({"role": "user", "content": results})
        for block, result in zip(blocks, results, strict=True):
            on_tool_result(block, result)
    return PromptResult(reply, EndReason.TURN_CAP)


def cut_off_results(blocks: Sequence[ToolUseBlock]) -> list[ToolResultBlockParam]:
    return [
        {
            "type": "tool_result",
            "tool_use_id": block.id,
            "content": f"{block.name} was not run because the reply was cut off.",
            "is_error": True,
        }
        for block in blocks
    ]
