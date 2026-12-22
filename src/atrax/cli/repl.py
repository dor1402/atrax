import json
import platform
import sys
import termios
from collections.abc import Sequence
from datetime import date
from pathlib import Path

import anthropic
from anthropic.types import Message, MessageParam, ToolResultBlockParam, ToolUseBlock, Usage

from atrax.agent.loop import EndReason, run_prompt
from atrax.agent.prompt import system_prompt
from atrax.agent.settings import Settings
from atrax.tools import Tool
from atrax.tools.bash import run_bash
from atrax.tools.files import list_files, read_file, write_file

NOT_SIGNED_IN = "Not signed in. Run `ant auth login` or set ANTHROPIC_API_KEY (see README.md, Run)."
PREVIEW_LIMIT = 80
LONG_COMMAND_LENGTH = 200


def main() -> None:
    root = Path.cwd()
    settings = Settings()
    system = system_prompt(cwd=root, os_name=platform.platform(terse=True), today=date.today())
    tools = [
        list_files(root),
        read_file(root),
        write_file(root),
        run_bash(root, approve=ask_to_run, timeout=settings.bash_timeout),
    ]
    repl(anthropic.Anthropic(), settings=settings, system=system, tools=tools)


def repl(
    client: anthropic.Anthropic, *, settings: Settings, system: str, tools: Sequence[Tool]
) -> None:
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
            answer(client, messages, line, settings=settings, system=system, tools=tools)


def answer(
    client: anthropic.Anthropic,
    messages: list[MessageParam],
    prompt: str,
    *,
    settings: Settings,
    system: str,
    tools: Sequence[Tool],
) -> None:
    if not (client.api_key or client.auth_token or client.credentials):
        print(f"Error: {NOT_SIGNED_IN}")
        return
    try:
        result = run_prompt(
            client,
            messages,
            prompt,
            settings=settings,
            system=system,
            tools=tools,
            on_turn=print_turn,
            on_tool_result=print_tool_result,
        )
    except anthropic.APIError as error:
        print(f"Error: {error.message}")
        return
    if result.end is EndReason.TURN_CAP:
        print(f"Stopped after {settings.max_turns} turns.")


def print_turn(reply: Message) -> None:
    print(usage_line(reply.usage))
    text = "".join(block.text for block in reply.content if block.type == "text")
    if text:
        print(escape_control_characters(text))
    if reply.stop_reason != "tool_use":
        return
    for block in reply.content:
        if block.type == "tool_use":
            print(call_line(block))


def usage_line(usage: Usage) -> str:
    return f"tokens: {usage.input_tokens:,} in, {usage.output_tokens:,} out"


def ask_to_run(command: str) -> bool:
    shown = escape_control_characters(command)
    print(shown)
    line_count = shown.count("\n") + 1
    character_count = len(shown.expandtabs())
    if line_count > 1 or character_count > LONG_COMMAND_LENGTH:
        print(f"(lines: {line_count}, characters: {character_count})")
    if sys.stdin.isatty():
        termios.tcflush(sys.stdin, termios.TCIFLUSH)
    try:
        reply = input("Run it? [y/N] ")
    except EOFError:
        print()
        return False
    return reply.lower() in ("y", "yes")


def print_tool_result(block: ToolUseBlock, result: ToolResultBlockParam) -> None:
    print(result_line(block, result))


def call_line(block: ToolUseBlock) -> str:
    tool_input = json.dumps(block.input, ensure_ascii=False)
    return f"tool: {escape_control_characters(block.name)} {preview(tool_input)}"


def result_line(block: ToolUseBlock, result: ToolResultBlockParam) -> str:
    first_line = next(iter(result["content"].splitlines()), "")
    marker = "error: " if result.get("is_error") else ""
    return f"  -> {escape_control_characters(block.name)}: {marker}{preview(first_line)}"


def preview(line: str) -> str:
    return escape_control_characters(line)[:PREVIEW_LIMIT]


def escape_control_characters(text: str) -> str:
    return "".join(
        character
        if character.isprintable() or character in "\n\t"
        else character.encode("unicode_escape").decode("ascii")
        for character in text
    )
