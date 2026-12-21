from collections.abc import Iterator
from types import SimpleNamespace

import anthropic
import pytest

from atrax.agent.settings import Settings
from atrax.cli.repl import main, repl
from tests.fakes import FakeClient, text_reply, tool_reply


def script_input(monkeypatch: pytest.MonkeyPatch, lines: list[str]) -> None:
    feed: Iterator[str] = iter(lines)

    def fake_input(prompt: str = "") -> str:
        try:
            return next(feed)
        except StopIteration:
            raise EOFError from None

    monkeypatch.setattr("builtins.input", fake_input)


def run_repl(client: FakeClient, settings: Settings | None = None) -> None:
    repl(client, settings=settings or Settings(), system="You are a test.")


def test_exit_command_ends_session(monkeypatch: pytest.MonkeyPatch) -> None:
    script_input(monkeypatch, ["/exit", "hello"])
    client = FakeClient([])

    run_repl(client)

    assert client.requests == []


def test_ctrl_d_ends_session(monkeypatch: pytest.MonkeyPatch) -> None:
    script_input(monkeypatch, [])
    client = FakeClient([])

    run_repl(client)

    assert client.requests == []


def test_blank_lines_are_skipped(monkeypatch: pytest.MonkeyPatch) -> None:
    script_input(monkeypatch, ["", "   ", "/exit"])
    client = FakeClient([])

    run_repl(client)

    assert client.requests == []


def test_prints_answer_and_usage_line(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    script_input(monkeypatch, ["hi"])
    client = FakeClient(
        [text_reply("Hello", thinking="secret", input_tokens=1234, output_tokens=567)]
    )

    run_repl(client)

    out = capsys.readouterr().out
    assert "tokens: 1,234 in, 567 out" in out
    assert "Hello" in out
    assert "secret" not in out


def test_history_kept_across_prompts(monkeypatch: pytest.MonkeyPatch) -> None:
    script_input(monkeypatch, ["first", "second"])
    client = FakeClient([text_reply("one"), text_reply("two")])

    run_repl(client)

    roles = [message["role"] for message in client.requests[1]["messages"]]
    assert roles == ["user", "assistant", "user"]


def test_turn_cap_prints_notice(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    script_input(monkeypatch, ["go"])
    call = [("toolu_1", "missing", {})]
    client = FakeClient([tool_reply(call), tool_reply(call)])

    run_repl(client, Settings(max_turns=2))

    assert "Stopped after 2 turns." in capsys.readouterr().out


def test_api_error_returns_to_prompt(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    script_input(monkeypatch, ["first", "second"])
    error = anthropic.APIConnectionError(message="offline", request=None)
    client = FakeClient([error, text_reply("back")])

    run_repl(client)

    out = capsys.readouterr().out
    assert "Error: offline" in out
    assert "back" in out


def test_turn_cap_prints_no_blank_line(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    script_input(monkeypatch, ["go"])
    call = [("toolu_1", "missing", {})]
    client = FakeClient([tool_reply(call), tool_reply(call)])

    run_repl(client, Settings(max_turns=2))

    assert "\n\nStopped" not in capsys.readouterr().out


def test_main_without_sign_in_exits_before_prompt(monkeypatch: pytest.MonkeyPatch) -> None:
    unsigned = SimpleNamespace(api_key=None, auth_token=None, credentials=None)
    monkeypatch.setattr("anthropic.Anthropic", lambda: unsigned)
    monkeypatch.setattr("atrax.cli.repl.repl", lambda *args, **kwargs: pytest.fail("repl ran"))

    with pytest.raises(SystemExit) as exit_info:
        main()

    assert exit_info.value.code != 0
