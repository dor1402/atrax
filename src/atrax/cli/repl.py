import json
import platform
import sys
import termios
import unicodedata
from collections.abc import Callable, Sequence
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
CONTROL_CATEGORIES = {"Cc", "Cs"}
DIRECTION_CHANGES = {"LRE", "RLE", "LRO", "RLO", "PDF", "LRI", "RLI", "FSI", "PDI"}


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
    shown = escape_unprintable(command)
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
    return f"tool: {escape_unprintable(block.name)} {input_preview(block.input)}"


def input_preview(tool_input: dict[str, object]) -> str:
    if "path" not in tool_input:
        return preview(json.dumps(tool_input, ensure_ascii=False))
    path_only = {"path": tool_input["path"]}
    path_part = escape_unprintable(json.dumps(path_only, ensure_ascii=False)).removesuffix("}")
    whole = escape_unprintable(json.dumps(path_only | tool_input, ensure_ascii=False))
    return whole[: max(PREVIEW_LIMIT, len(path_part))]


def result_line(block: ToolUseBlock, result: ToolResultBlockParam) -> str:
    first_line = next(iter(result["content"].splitlines()), "")
    marker = "error: " if result.get("is_error") else ""
    return f"  -> {escape_unprintable(block.name)}: {marker}{preview(first_line)}"


def preview(line: str) -> str:
    return escape_unprintable(line)[:PREVIEW_LIMIT]


def escape_unprintable(text: str) -> str:
    return escape_characters(text, lambda character: not character.isprintable())


def escape_control_characters(text: str) -> str:
    return escape_characters(text, is_control_character)


def is_control_character(character: str) -> bool:
    return (
        unicodedata.category(character) in CONTROL_CATEGORIES
        or unicodedata.bidirectional(character) in DIRECTION_CHANGES
    )


def escape_characters(text: str, needs_escape: Callable[[str], bool]) -> str:
    return "".join(
        character.encode("unicode_escape").decode("ascii")
        if character not in "\n\t" and needs_escape(character)
        else character
        for character in text
    )
