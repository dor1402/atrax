import os
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from anthropic.types import ToolResultBlockParam

from atrax.tools import run_tools
from atrax.tools.bash import run_bash
from tests.fakes import tool_reply


def _run(
    root: Path,
    command: str,
    *,
    approve: Callable[[str], bool] = lambda _: True,
    timeout: float = 5,
) -> ToolResultBlockParam:
    tool = run_bash(root, approve=approve, timeout=timeout)
    reply = tool_reply([("toolu_1", tool.name, {"command": command})])
    [result] = run_tools(reply.content, [tool])
    return result


def test_runs_in_root(tmp_path: Path) -> None:
    result = _run(tmp_path, "pwd")

    assert "is_error" not in result
    assert str(tmp_path.resolve()) in str(result["content"])


def test_approve_gets_the_command(tmp_path: Path) -> None:
    seen: list[str] = []

    def approve(command: str) -> bool:
        seen.append(command)
        return True

    _run(tmp_path, "echo hi && ls", approve=approve)

    assert seen == ["echo hi && ls"]


def test_declined_command_does_not_run(tmp_path: Path) -> None:
    result = _run(tmp_path, "touch made.txt", approve=lambda _: False)

    assert result.get("is_error") is True
    assert not (tmp_path / "made.txt").exists()


def test_nonzero_exit_is_a_normal_result(tmp_path: Path) -> None:
    result = _run(tmp_path, "exit 3")

    assert "is_error" not in result
    assert "3" in str(result["content"])


def test_timeout_is_error(tmp_path: Path) -> None:
    result = _run(tmp_path, "sleep 5", timeout=0.2)

    assert result.get("is_error") is True
    assert "TimeoutExpired" not in str(result["content"])


def test_stderr_is_in_the_result(tmp_path: Path) -> None:
    result = _run(tmp_path, "echo oops >&2")

    assert "is_error" not in result
    assert "oops" in str(result["content"])


def test_bytes_that_are_not_utf8_keep_the_result(tmp_path: Path) -> None:
    result = _run(tmp_path, "printf '\\377'; exit 7")

    assert "is_error" not in result
    assert "7" in str(result["content"])


@pytest.fixture
def typed_input() -> Iterator[None]:
    read_end, write_end = os.pipe()
    os.write(write_end, b"typed-into-repl\n")
    os.close(write_end)
    saved = os.dup(0)
    os.dup2(read_end, 0)
    os.close(read_end)
    yield
    os.dup2(saved, 0)
    os.close(saved)


@pytest.mark.usefixtures("typed_input")
def test_command_does_not_read_repl_input(tmp_path: Path) -> None:
    result = _run(tmp_path, "cat")

    assert "typed-into-repl" not in str(result["content"])
