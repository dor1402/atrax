import platform
import sys
from datetime import date
from pathlib import Path

import anthropic
from anthropic.types import Message, MessageParam, Usage

from atrax.agent.loop import run_prompt
from atrax.agent.prompt import system_prompt
from atrax.agent.settings import Settings

NOT_SIGNED_IN = "Not signed in. Run `ant auth login` or set ANTHROPIC_API_KEY (see README.md, Run)."


def main() -> None:
    client = anthropic.Anthropic()
    if not (client.api_key or client.auth_token or client.credentials):
        sys.exit(NOT_SIGNED_IN)
    system = system_prompt(
        cwd=Path.cwd(), os_name=platform.platform(terse=True), today=date.today()
    )
    repl(client, settings=Settings(), system=system)


def repl(client: anthropic.Anthropic, *, settings: Settings, system: str) -> None:
    messages: list[MessageParam] = []
    while True:
        try:
            line = input("> ").strip()
        except EOFError:
            print()
            return
        if line == "/exit":
            return
        if line:
            answer(client, messages, line, settings=settings, system=system)


def answer(
    client: anthropic.Anthropic,
    messages: list[MessageParam],
    prompt: str,
    *,
    settings: Settings,
    system: str,
) -> None:
    try:
        reply = run_prompt(
            client,
            messages,
            prompt,
            settings=settings,
            system=system,
            tools=[],
            on_turn=print_usage,
        )
    except anthropic.APIError as error:
        print(f"Error: {error.message}")
        return
    text = "".join(block.text for block in reply.content if block.type == "text")
    if text:
        print(text)
    if reply.stop_reason == "tool_use":
        print(f"Stopped after {settings.max_turns} turns.")


def print_usage(reply: Message) -> None:
    print(usage_line(reply.usage))


def usage_line(usage: Usage) -> str:
    return f"tokens: {usage.input_tokens:,} in, {usage.output_tokens:,} out"
