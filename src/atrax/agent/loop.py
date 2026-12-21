from collections.abc import Callable, Sequence

import anthropic
from anthropic.types import Message, MessageParam

from atrax.agent.settings import Settings
from atrax.tools import Tool, run_tools, tool_param


def run_prompt(
    client: anthropic.Anthropic,
    messages: list[MessageParam],
    prompt: str,
    *,
    settings: Settings,
    system: str,
    tools: Sequence[Tool],
    on_turn: Callable[[Message], None],
) -> Message:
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
        if reply.stop_reason != "tool_use":
            return reply
        blocks = [block for block in reply.content if block.type == "tool_use"]
        messages.append({"role": "user", "content": run_tools(blocks, tools)})
    return reply
