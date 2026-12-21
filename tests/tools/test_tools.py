from atrax.tools import run_tools, tool_param
from tests.fakes import echo_tool, tool_reply


def test_tool_param_lists_name_description_and_schema() -> None:
    tool = echo_tool()

    assert tool_param(tool) == {
        "name": "echo",
        "description": "Returns echo input.",
        "input_schema": tool.input_schema,
    }


def test_run_tools_keeps_block_order_and_ids() -> None:
    reply = tool_reply([("toolu_1", "echo", {"text": "a"}), ("toolu_2", "echo", {"text": "b"})])

    assert run_tools(reply.content, [echo_tool()]) == [
        {"type": "tool_result", "tool_use_id": "toolu_1", "content": "echo: a"},
        {"type": "tool_result", "tool_use_id": "toolu_2", "content": "echo: b"},
    ]


def test_run_tools_unknown_tool_is_error_result() -> None:
    reply = tool_reply([("toolu_1", "missing", {})])

    assert run_tools(reply.content, [echo_tool()]) == [
        {
            "type": "tool_result",
            "tool_use_id": "toolu_1",
            "content": "Unknown tool: missing",
            "is_error": True,
        }
    ]
