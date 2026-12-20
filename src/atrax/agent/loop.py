from collections.abc import Callable, Sequence

import anthropic
from anthropic.types import Message, MessageParam

from atrax.tools import Tool, run_tools, tool_param

MODEL = "claude-opus-5-5"
MAX_TOKENS = 16_000
MAX_TURNS = 25


def run_prompt(
    client: anthropic.Anthropic,
    messages: list[MessageParam],
    prompt: str,
    *,
    system: str,
    tools: Sequence[Tool],
    on_turn: Callable[[Message], None],
    max_turns: int = MAX_TURNS,
) -> Message:
    if max_turns < 1:
        raise ValueError(f"max_turns must be at least 1, got {max_turns}")
    messages.append({"role": "user", "content": prompt})
    tool_kwargs = {"tools": [tool_param(tool) for tool in tools]} if tools else {}
    for _ in range(max_turns):
        reply = client.messages.create(
            model=MODEL, max_tokens=MAX_TOKENS, system=system, messages=messages, **tool_kwargs
        )
        messages.append({"role": "assistant", "content": reply.content})
        on_turn(reply)
        if reply.stop_reason != "tool_use":
            return reply
        blocks = [block for block in reply.content if block.type == "tool_use"]
        messages.append({"role": "user", "content": run_tools(blocks, tools)})
    return reply
