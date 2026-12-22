from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Protocol

import anthropic
import pytest

from atrax.agent.settings import Settings
from atrax.cli.repl import ask_to_run, repl, tool_lines, usage_line
from atrax.tools import Tool
from atrax.tools.bash import run_bash
from tests.fakes import FakeClient, call_tool, echo_tool, text_reply, tool_reply

TypeLines = Callable[[list[str]], None]


class RunSession(Protocol):
    def __call__(
        self,
        lines: list[str],
        client: FakeClient,
        settings: Settings | None = None,
        tools: Sequence[Tool] = (),
    ) -> None: ...


@pytest.fixture
def type_lines(monkeypatch: pytest.MonkeyPatch) -> TypeLines:
    def type_all(lines: list[str]) -> None:
        feed = iter(lines)

        def fake_input(prompt: str = "") -> str:
            try:
                return next(feed)
            except StopIteration:
                raise EOFError from None

        monkeypatch.setattr("builtins.input", fake_input)

    return type_all


@pytest.fixture
def run_session(type_lines: TypeLines) -> RunSession:
    def run(
        lines: list[str],
        client: FakeClient,
        settings: Settings | None = None,
        tools: Sequence[Tool] = (),
    ) -> None:
        type_lines(lines)
        repl(client, settings=settings or Settings(), system="You are a test.", tools=tools)

    return run


def echo_lines(text: str) -> list[str]:
    [block] = tool_reply([("toolu_1", "echo", {"text": text})]).content
    return tool_lines(block, call_tool(echo_tool(), block.input))


def test_exit_command_ends_session(run_session: RunSession) -> None:
    client = FakeClient([])

    run_session(["/exit", "hello"], client)

    assert client.requests == []


def test_ctrl_d_ends_session(run_session: RunSession) -> None:
    client = FakeClient([])

    run_session([], client)

    assert client.requests == []


def test_blank_lines_are_skipped(run_session: RunSession) -> None:
    client = FakeClient([])

    run_session(["", "   ", "/exit"], client)

    assert client.requests == []


def test_prints_answer_and_usage_line(
    run_session: RunSession, capsys: pytest.CaptureFixture[str]
) -> None:
    client = FakeClient(
        [text_reply("Hello", thinking="secret", input_tokens=1234, output_tokens=567)]
    )

    run_session(["hi"], client)

    out = capsys.readouterr().out
    assert "tokens: 1,234 in, 567 out" in out
    assert "Hello" in out
    assert "secret" not in out


def test_history_kept_across_prompts(run_session: RunSession) -> None:
    client = FakeClient([text_reply("one"), text_reply("two")])

    run_session(["first", "second"], client)

    roles = [message["role"] for message in client.requests[1]["messages"]]
    assert roles == ["user", "assistant", "user"]


def test_turn_cap_prints_notice(
    run_session: RunSession, capsys: pytest.CaptureFixture[str]
) -> None:
    call = [("toolu_1", "missing", {})]
    client = FakeClient([tool_reply(call), tool_reply(call)])

    run_session(["go"], client, Settings(max_turns=2))

    assert "Stopped after 2 turns." in capsys.readouterr().out


def test_api_error_returns_to_prompt(
    run_session: RunSession, capsys: pytest.CaptureFixture[str]
) -> None:
    error = anthropic.APIConnectionError(message="offline", request=None)
    client = FakeClient([error, text_reply("back")])

    run_session(["first", "second"], client)

    out = capsys.readouterr().out
    assert "Error: offline" in out
    assert "back" in out


def test_reply_without_text_prints_only_usage(
    run_session: RunSession, capsys: pytest.CaptureFixture[str]
) -> None:
    reply = text_reply("")
    client = FakeClient([reply])

    run_session(["go", "/exit"], client)

    assert capsys.readouterr().out.splitlines() == [usage_line(reply.usage)]


def test_prompt_without_sign_in_returns_to_prompt(
    run_session: RunSession, capsys: pytest.CaptureFixture[str]
) -> None:
    client = FakeClient([])
    client.api_key = None

    run_session(["hi"], client)

    assert "Error:" in capsys.readouterr().out
    assert client.requests == []


def test_tool_call_prints_call_and_result(
    run_session: RunSession, capsys: pytest.CaptureFixture[str]
) -> None:
    client = FakeClient(
        [tool_reply([("toolu_1", "echo", {"text": "hi\nthere"})]), text_reply("done")]
    )

    run_session(["go"], client, tools=[echo_tool()])

    lines = capsys.readouterr().out.splitlines()
    call = lines.index('tool: echo {"text": "hi\\nthere"}')
    assert lines[call + 1] == "  -> echo: hi"
    assert "done" in lines[call + 2 :]


def test_error_result_is_marked(
    run_session: RunSession, capsys: pytest.CaptureFixture[str]
) -> None:
    client = FakeClient([tool_reply([("toolu_1", "missing", {})]), text_reply("done")])

    run_session(["go"], client)

    lines = capsys.readouterr().out.splitlines()
    assert any(line.startswith("  -> error: ") for line in lines)


def test_empty_result_prints_two_lines() -> None:
    [block] = tool_reply([("toolu_1", "read_file", {"path": "empty.txt"})]).content
    result = {"type": "tool_result", "tool_use_id": block.id, "content": ""}

    assert len(tool_lines(block, result)) == 2


@pytest.mark.parametrize("character", ["a", "\x9b"], ids=["plain", "escaped"])
def test_long_input_and_result_are_cut(character: str) -> None:
    call_line, result_line = echo_lines(character * 500)

    assert len(call_line) == len("tool: echo ") + 80
    assert len(result_line) == len("  -> ") + 80


def test_tool_lines_show_control_characters() -> None:
    call_line, result_line = echo_lines("a\x9bb\u202ec")

    assert call_line.isprintable()
    assert result_line.isprintable()
    assert "a\\x9bb\\u202ec" in call_line
    assert "a\\x9bb\\u202ec" in result_line


@pytest.mark.parametrize(
    ("lines", "approved"),
    [(["y"], True), (["YES"], True), (["n"], False), ([""], False), ([], False)],
    ids=["y", "YES", "n", "empty line", "EOFError"],
)
def test_ask_to_run(type_lines: TypeLines, lines: list[str], approved: bool) -> None:
    type_lines(lines)

    assert ask_to_run("ls") is approved


def test_ask_to_run_shows_control_characters(
    type_lines: TypeLines, capsys: pytest.CaptureFixture[str]
) -> None:
    type_lines(["n"])

    ask_to_run("rm -rf stuff\r\x1b[2Kls\n\techo " + "x" * 500)

    out = capsys.readouterr().out
    assert "rm -rf stuff\\r\\x1b[2Kls\n\techo " + "x" * 500 in out
    assert "\r" not in out
    assert "\x1b" not in out


def test_text_before_a_tool_call_prints_before_the_command(
    run_session: RunSession, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    reply = tool_reply([("toolu_1", "bash", {"command": "rm -rf build"})])
    reply.content = [*text_reply("I will delete the build folder").content, *reply.content]
    client = FakeClient([reply, text_reply("done")])

    run_session(["go", "n"], client, tools=[run_bash(tmp_path, approve=ask_to_run, timeout=5)])

    lines = capsys.readouterr().out.splitlines()
    assert lines.index("I will delete the build folder") < lines.index("rm -rf build")
    assert lines.count("done") == 1


def test_ask_to_run_counts_lines_of_a_long_command(
    type_lines: TypeLines, capsys: pytest.CaptureFixture[str]
) -> None:
    type_lines(["n"])

    ask_to_run("rm -rf stuff" + "\n" * 200 + "ls")

    assert "201" in capsys.readouterr().out.splitlines()[-1]


def test_reply_text_shows_control_characters(
    run_session: RunSession, capsys: pytest.CaptureFixture[str]
) -> None:
    client = FakeClient([text_reply("before\x1b[8mafter")])

    run_session(["go"], client)

    assert "before\\x1b[8mafter" in capsys.readouterr().out.splitlines()
