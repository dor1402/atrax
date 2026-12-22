from anthropic.types import ToolResultBlockParam

from atrax.tools import Tool, ToolInput, run_tools
from tests.fakes.replies import tool_reply


class EchoInput(ToolInput):
    text: str


def echo_tool(name: str = "echo") -> Tool[EchoInput]:
    return Tool(
        name=name,
        description=f"Returns {name} input.",
        input_model=EchoInput,
        run=lambda tool_input: f"{name}: {tool_input.text}",
    )


def failing_tool(error: Exception) -> Tool[EchoInput]:
    def run(tool_input: EchoInput) -> str:
        raise error

    return Tool(name="explode", description="Always fails.", input_model=EchoInput, run=run)


def call_tool(tool: Tool, tool_input: dict[str, object]) -> ToolResultBlockParam:
    reply = tool_reply([("toolu_1", tool.name, tool_input)])
    [result] = run_tools(reply.content, [tool])
    return result
