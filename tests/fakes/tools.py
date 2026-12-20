from atrax.tools import Tool


def echo_tool(name: str = "echo") -> Tool:
    return Tool(
        name=name,
        description=f"Returns {name} input.",
        input_schema={"type": "object", "properties": {"text": {"type": "string"}}},
        run=lambda tool_input: f"{name}: {tool_input['text']}",
    )
