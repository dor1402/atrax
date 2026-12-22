from typing import Protocol

import anthropic
import pytest

from atrax.agent.settings import Settings
from atrax.cli.repl import repl, usage_line
from tests.fakes import FakeClient, text_reply, tool_reply


class RunSession(Protocol):
    def __call__(
        self, lines: list[str], client: FakeClient, settings: Settings | None = None
    ) -> None: ...


@pytest.fixture
def run_session(monkeypatch: pytest.MonkeyPatch) -> RunSession:
    def run(lines: list[str], client: FakeClient, settings: Settings | None = None) -> None:
        feed = iter(lines)

        def fake_input(prompt: str = "") -> str:
            try:
                return next(feed)
            except StopIteration:
                raise EOFError from None

        monkeypatch.setattr("builtins.input", fake_input)
        repl(client, settings=settings or Settings(), system="You are a test.")

    return run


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
