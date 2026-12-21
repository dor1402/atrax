from pathlib import Path

from anthropic.types import ToolResultBlockParam

from atrax.tools import run_tools
from atrax.tools.bash import run_bash
from tests.fakes import tool_reply


def _run(
    root: Path, command: str, *, approve: bool = True, timeout: float = 5
) -> ToolResultBlockParam:
    tool = run_bash(root, approve=lambda _: approve, timeout=timeout)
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

    tool = run_bash(tmp_path, approve=approve, timeout=5)
    reply = tool_reply([("toolu_1", tool.name, {"command": "echo hi && ls"})])
    run_tools(reply.content, [tool])

    assert seen == ["echo hi && ls"]


def test_declined_command_does_not_run(tmp_path: Path) -> None:
    result = _run(tmp_path, "touch made.txt", approve=False)

    assert result.get("is_error") is True
    assert not (tmp_path / "made.txt").exists()


def test_nonzero_exit_is_a_normal_result(tmp_path: Path) -> None:
    result = _run(tmp_path, "exit 3")

    assert "is_error" not in result
    assert "3" in str(result["content"])


def test_timeout_is_error(tmp_path: Path) -> None:
    result = _run(tmp_path, "sleep 5", timeout=0.2)

    assert result.get("is_error") is True
