from pydantic import BaseModel, ValidationError, field_validator

from atrax.tools import Tool, ToolError, run_tools, tool_param
from tests.fakes import EchoInput, echo_tool, failing_tool, tool_reply


def test_tool_param_lists_name_description_and_schema() -> None:
    tool = echo_tool()

    assert tool_param(tool) == {
        "name": "echo",
        "description": "Returns echo input.",
        "input_schema": EchoInput.model_json_schema(),
    }


def test_tool_param_sends_model_schema() -> None:
    assert tool_param(echo_tool())["input_schema"] == EchoInput.model_json_schema()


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


def _recording_tool(calls: list[EchoInput]) -> Tool[EchoInput]:
    def run(tool_input: EchoInput) -> str:
        calls.append(tool_input)
        return "ran"

    return Tool(name="echo", description="Echo.", input_model=EchoInput, run=run)


def test_invalid_input_is_error_and_run_not_called() -> None:
    calls: list[EchoInput] = []
    reply = tool_reply([("toolu_1", "echo", {"wrong": 1})])

    [result] = run_tools(reply.content, [_recording_tool(calls)])

    assert result["is_error"] is True
    assert "echo" in result["content"]
    assert "text" in result["content"]
    assert calls == []


def test_tool_error_message_becomes_error_result() -> None:
    reply = tool_reply([("toolu_1", "explode", {"text": "a"})])

    assert run_tools(reply.content, [failing_tool(ToolError("no such file"))]) == [
        {
            "type": "tool_result",
            "tool_use_id": "toolu_1",
            "content": "no such file",
            "is_error": True,
        }
    ]


def test_unexpected_exception_becomes_error_result() -> None:
    reply = tool_reply([("toolu_1", "explode", {"text": "a"})])

    [result] = run_tools(reply.content, [failing_tool(ValueError("boom"))])

    assert result["is_error"] is True
    assert "explode" in result["content"]
    assert "ValueError" in result["content"]
    assert "boom" in result["content"]


def test_empty_tool_error_message_still_gives_content() -> None:
    reply = tool_reply([("toolu_1", "explode", {"text": "a"})])

    [result] = run_tools(reply.content, [failing_tool(ToolError())])

    assert result["is_error"] is True
    assert "explode" in result["content"]


class BrokenCheckInput(BaseModel):
    text: str

    @field_validator("text", mode="before")
    @classmethod
    def strip(cls, value: str) -> str:
        return value.strip()


def test_unexpected_error_in_input_check_becomes_error_result() -> None:
    tool = Tool(name="echo", description="Echo.", input_model=BrokenCheckInput, run=str)
    reply = tool_reply([("toolu_1", "echo", {"text": 1})])

    [result] = run_tools(reply.content, [tool])

    assert result["is_error"] is True
    assert "echo" in result["content"]
    assert "AttributeError" in result["content"]


def test_unknown_field_is_error_and_run_not_called() -> None:
    calls: list[EchoInput] = []
    reply = tool_reply([("toolu_1", "echo", {"text": "a", "limt": 1})])

    [result] = run_tools(reply.content, [_recording_tool(calls)])

    assert result["is_error"] is True
    assert "limt" in result["content"]
    assert calls == []


def test_validation_error_inside_run_is_failure_not_bad_input() -> None:
    try:
        EchoInput.model_validate({})
    except ValidationError as error:
        inner_error = error
    reply = tool_reply([("toolu_1", "explode", {"text": "a"})])

    [result] = run_tools(reply.content, [failing_tool(inner_error)])

    assert result["is_error"] is True
    assert "explode" in result["content"]
    assert "ValidationError" in result["content"]
