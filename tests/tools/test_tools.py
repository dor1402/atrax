from pydantic import BaseModel, ValidationError, field_validator

from atrax.tools import Tool, ToolError, ToolInput, run_tools, tool_param
from tests.fakes import EchoInput, call_tool, echo_tool, failing_tool, tool_reply


def test_tool_param_lists_name_description_and_schema() -> None:
    tool = echo_tool()

    assert tool_param(tool) == {
        "name": "echo",
        "description": "Returns echo input.",
        "input_schema": EchoInput.model_json_schema(),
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


def _recording_tool(calls: list[BaseModel], input_model: type[BaseModel] = EchoInput) -> Tool:
    def run(tool_input: BaseModel) -> str:
        calls.append(tool_input)
        return "ran"

    return Tool(name="echo", description="Echo.", input_model=input_model, run=run)


def test_invalid_input_is_error_and_run_not_called() -> None:
    calls: list[BaseModel] = []

    result = call_tool(_recording_tool(calls), {"wrong": 1})

    assert result["is_error"] is True
    assert "echo" in result["content"]
    assert "text" in result["content"]
    assert calls == []


def test_tool_error_message_becomes_error_result() -> None:
    assert call_tool(failing_tool(ToolError("no such file")), {"text": "a"}) == {
        "type": "tool_result",
        "tool_use_id": "toolu_1",
        "content": "no such file",
        "is_error": True,
    }


def test_unexpected_exception_becomes_error_result() -> None:
    result = call_tool(failing_tool(ValueError("boom")), {"text": "a"})

    assert result["is_error"] is True
    assert "explode" in result["content"]
    assert "ValueError" in result["content"]
    assert "boom" in result["content"]


def test_empty_tool_error_message_still_gives_content() -> None:
    result = call_tool(failing_tool(ToolError()), {"text": "a"})

    assert result["is_error"] is True
    assert "explode" in result["content"]


class BrokenCheckInput(ToolInput):
    text: str

    @field_validator("text", mode="before")
    @classmethod
    def strip(cls, value: str) -> str:
        return value.strip()


def test_unexpected_error_in_input_check_becomes_error_result() -> None:
    tool = Tool(name="echo", description="Echo.", input_model=BrokenCheckInput, run=str)

    result = call_tool(tool, {"text": 1})

    assert result["is_error"] is True
    assert "echo" in result["content"]
    assert "AttributeError" in result["content"]


class InputWithoutToolInput(BaseModel):
    text: str


def test_unknown_field_is_error_and_run_not_called() -> None:
    calls: list[BaseModel] = []

    result = call_tool(_recording_tool(calls, InputWithoutToolInput), {"text": "a", "limt": 1})

    assert result["is_error"] is True
    assert "limt" in result["content"]
    assert calls == []


def test_validation_error_inside_run_is_failure_not_bad_input() -> None:
    try:
        EchoInput.model_validate({})
    except ValidationError as error:
        inner_error = error

    result = call_tool(failing_tool(inner_error), {"text": "a"})

    assert result["is_error"] is True
    assert "explode" in result["content"]
    assert "ValidationError" in result["content"]
