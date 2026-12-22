from dataclasses import replace

import pytest
from anthropic.types import Message, MessageParam, ToolResultBlockParam, ToolUseBlock

from atrax.agent.loop import EndReason, PromptResult, run_prompt
from atrax.agent.settings import Settings
from atrax.tools import Tool
from tests.fakes import EchoInput, FakeClient, echo_tool, text_reply, tool_reply

SYSTEM = "You are a test."


def run(
    client: FakeClient,
    messages: list[MessageParam],
    tools: list[Tool] | None = None,
    on_turn=lambda reply: None,
    settings: Settings | None = None,
    on_tool_result=lambda block, result: None,
) -> PromptResult:
    return run_prompt(
        client,
        messages,
        "hello",
        settings=settings or Settings(),
        system=SYSTEM,
        tools=tools or [],
        on_turn=on_turn,
        on_tool_result=on_tool_result,
    )


def echo_and_shout() -> tuple[Message, list[Tool]]:
    reply = tool_reply([("toolu_1", "echo", {"text": "a"}), ("toolu_2", "shout", {"text": "b"})])
    return reply, [echo_tool(), echo_tool("shout")]


def test_end_turn_returns_after_one_call() -> None:
    answer = text_reply("hi")
    client = FakeClient([answer])
    messages: list[MessageParam] = []

    result = run(client, messages)

    assert result.reply is answer
    assert result.end is EndReason.ANSWERED
    assert len(client.requests) == 1
    assert messages == [
        {"role": "user", "content": "hello"},
        {"role": "assistant", "content": answer.content},
    ]


def test_request_uses_model_settings() -> None:
    client = FakeClient([text_reply("hi")])

    run(client, [], settings=Settings(model="test-model", max_tokens=123))

    request = client.requests[0]
    assert request["model"] == "test-model"
    assert request["max_tokens"] == 123
    assert request["system"] == SYSTEM
    for key in ("thinking", "tool_choice", "stream", "output_config"):
        assert key not in request


def test_appends_whole_content_with_thinking() -> None:
    answer = text_reply("hi", thinking="hmm")
    messages: list[MessageParam] = []

    run(FakeClient([answer]), messages)

    assert messages[1]["content"] == answer.content
    assert messages[1]["content"][0].type == "thinking"


def test_on_turn_called_once_per_reply() -> None:
    first = tool_reply([("toolu_1", "echo", {"text": "a"})])
    second = text_reply("done")
    seen: list[Message] = []

    run(FakeClient([first, second]), [], [echo_tool()], seen.append)

    assert seen == [first, second]
    assert seen[0] is first
    assert seen[1] is second


def test_parallel_tools_results_in_one_message() -> None:
    reply, tools = echo_and_shout()
    client = FakeClient([reply, text_reply("done")])

    run(client, [], tools)

    second_messages = client.requests[1]["messages"]
    assert second_messages[-1] == {
        "role": "user",
        "content": [
            {"type": "tool_result", "tool_use_id": "toolu_1", "content": "echo: a"},
            {"type": "tool_result", "tool_use_id": "toolu_2", "content": "shout: b"},
        ],
    }


def test_on_tool_result_called_per_tool_in_order() -> None:
    reply, tools = echo_and_shout()
    seen: list[tuple[ToolUseBlock, ToolResultBlockParam]] = []

    run(
        FakeClient([reply, text_reply("done")]),
        [],
        tools,
        on_tool_result=lambda block, result: seen.append((block, result)),
    )

    assert seen == [
        (reply.content[0], {"type": "tool_result", "tool_use_id": "toolu_1", "content": "echo: a"}),
        (
            reply.content[1],
            {"type": "tool_result", "tool_use_id": "toolu_2", "content": "shout: b"},
        ),
    ]


def test_unknown_tool_returns_error_result() -> None:
    client = FakeClient([tool_reply([("toolu_1", "missing", {})]), text_reply("done")])
    messages: list[MessageParam] = []

    run(client, messages, [echo_tool()])

    assert messages[2] == {
        "role": "user",
        "content": [
            {
                "type": "tool_result",
                "tool_use_id": "toolu_1",
                "content": "Unknown tool: missing",
                "is_error": True,
            }
        ],
    }


def test_turn_cap_stops_and_keeps_history_valid() -> None:
    script: list[Message | Exception] = [
        tool_reply([(f"toolu_{turn}", "echo", {"text": "a"})]) for turn in range(5)
    ]
    client = FakeClient(script)
    messages: list[MessageParam] = []

    result = run(client, messages, [echo_tool()], settings=Settings(max_turns=3))

    assert len(client.requests) == 3
    assert result.end is EndReason.TURN_CAP
    assert messages[-1]["role"] == "user"
    assert messages[-1]["content"] == [
        {"type": "tool_result", "tool_use_id": "toolu_2", "content": "echo: a"}
    ]


def test_tools_sent_and_left_out_when_empty() -> None:
    tool = echo_tool()
    with_tools = FakeClient([text_reply("hi")])
    without_tools = FakeClient([text_reply("hi")])

    run(with_tools, [], [tool])
    run(without_tools, [])

    assert with_tools.requests[0]["tools"] == [
        {
            "name": tool.name,
            "description": tool.description,
            "input_schema": EchoInput.model_json_schema(),
        }
    ]
    assert "tools" not in without_tools.requests[0]


def test_failing_on_tool_result_keeps_tool_results_in_history() -> None:
    def explode(block: ToolUseBlock, result: ToolResultBlockParam) -> None:
        raise RuntimeError("print failed")

    messages: list[MessageParam] = []
    client = FakeClient([tool_reply([("toolu_1", "echo", {"text": "a"})])])

    with pytest.raises(RuntimeError, match="print failed"):
        run(client, messages, [echo_tool()], on_tool_result=explode)

    assert messages[-1] == {
        "role": "user",
        "content": [{"type": "tool_result", "tool_use_id": "toolu_1", "content": "echo: a"}],
    }


def test_cut_off_tool_calls_get_error_results_and_do_not_run() -> None:
    reply = tool_reply(
        [("toolu_1", "echo", {"text": "a"}), ("toolu_2", "echo", {"text": "b"})],
        stop_reason="max_tokens",
    )
    ran: list[EchoInput] = []
    tool = replace(echo_tool(), run=lambda tool_input: ran.append(tool_input) or "ran")
    reported: list[ToolResultBlockParam] = []
    messages: list[MessageParam] = []

    result = run(
        FakeClient([reply]),
        messages,
        [tool],
        on_tool_result=lambda block, tool_result: reported.append(tool_result),
    )

    assert result.reply is reply
    assert ran == []
    assert reported == []
    assert messages[-1]["role"] == "user"
    assert [
        (tool_result["tool_use_id"], tool_result["is_error"])
        for tool_result in messages[-1]["content"]
    ] == [("toolu_1", True), ("toolu_2", True)]
