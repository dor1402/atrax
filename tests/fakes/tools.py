from pydantic import BaseModel

from atrax.tools import Tool


class EchoInput(BaseModel):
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
