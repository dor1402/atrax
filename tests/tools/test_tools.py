from atrax.tools import Tool, run_tools, tool_param
from tests.fakes import tool_reply


def upper_tool() -> Tool:
    return Tool(
        name="upper",
        description="Upper-cases text.",
        input_schema={"type": "object", "properties": {"text": {"type": "string"}}},
        run=lambda tool_input: str(tool_input["text"]).upper(),
    )


def test_tool_param_lists_name_description_and_schema() -> None:
    tool = upper_tool()

    assert tool_param(tool) == {
        "name": "upper",
        "description": "Upper-cases text.",
        "input_schema": tool.input_schema,
    }


def test_run_tools_keeps_block_order_and_ids() -> None:
    reply = tool_reply([("toolu_1", "upper", {"text": "a"}), ("toolu_2", "upper", {"text": "b"})])

    assert run_tools(reply.content, [upper_tool()]) == [
        {"type": "tool_result", "tool_use_id": "toolu_1", "content": "A"},
        {"type": "tool_result", "tool_use_id": "toolu_2", "content": "B"},
    ]


def test_run_tools_unknown_tool_is_error_result() -> None:
    reply = tool_reply([("toolu_1", "missing", {})])

    assert run_tools(reply.content, [upper_tool()]) == [
        {
            "type": "tool_result",
            "tool_use_id": "toolu_1",
            "content": "Unknown tool: missing",
            "is_error": True,
        }
    ]
