import subprocess
from collections.abc import Callable
from pathlib import Path

from pydantic import BaseModel, ConfigDict

from atrax.tools import Tool, ToolError


class BashInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    command: str


def run_bash(root: Path, *, approve: Callable[[str], bool], timeout: float) -> Tool[BashInput]:
    def run(tool_input: BashInput) -> str:
        if not approve(tool_input.command):
            raise ToolError("The user declined to run this command.")
        try:
            done = subprocess.run(
                tool_input.command,
                shell=True,
                cwd=root,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                errors="replace",
                timeout=timeout,
            )
        except subprocess.TimeoutExpired as error:
            raise ToolError(f"Command timed out after {timeout} seconds.") from error
        return _format_result(done)

    return Tool(
        name="bash",
        description=(
            "Runs a shell command in the project folder and returns its exit code, stdout and "
            "stderr. The user approves every command before it runs. Redirect the output of a "
            "background command, as in `cmd > log 2>&1 &`, or the call waits until it times out."
        ),
        input_model=BashInput,
        run=run,
    )


def _format_result(done: subprocess.CompletedProcess[str]) -> str:
    parts = [f"exit code: {done.returncode}"]
    if done.stdout:
        parts.append(f"stdout:\n{done.stdout}")
    if done.stderr:
        parts.append(f"stderr:\n{done.stderr}")
    return "\n".join(parts)
