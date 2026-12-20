import pytest
from anthropic.types import Message, MessageParam

from atrax.agent.loop import MAX_TOKENS, MODEL, run_prompt
from atrax.tools import Tool
from tests.fakes import FakeClient, text_reply, tool_reply

SYSTEM = "You are a test."


def echo_tool(name: str = "echo") -> Tool:
    return Tool(
        name=name,
        description=f"Returns {name} input.",
        input_schema={"type": "object", "properties": {"text": {"type": "string"}}},
        run=lambda tool_input: f"{name}: {tool_input['text']}",
    )


def run(
    client: FakeClient,
    messages: list[MessageParam],
    tools: list[Tool] | None = None,
    on_turn=lambda reply: None,
    **kwargs: int,
) -> Message:
    return run_prompt(
        client,
        messages,
        "hello",
        system=SYSTEM,
        tools=tools or [],
        on_turn=on_turn,
        **kwargs,
    )


def test_end_turn_returns_after_one_call() -> None:
    answer = text_reply("hi")
    client = FakeClient([answer])
    messages: list[MessageParam] = []

    reply = run(client, messages)

    assert reply is answer
    assert len(client.requests) == 1
    assert messages == [
        {"role": "user", "content": "hello"},
        {"role": "assistant", "content": answer.content},
    ]


def test_request_uses_model_settings() -> None:
    client = FakeClient([text_reply("hi")])

    run(client, [])

    request = client.requests[0]
    assert request["model"] == MODEL
    assert request["max_tokens"] == MAX_TOKENS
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
    client = FakeClient(
        [
            tool_reply([("toolu_1", "echo", {"text": "a"}), ("toolu_2", "shout", {"text": "b"})]),
            text_reply("done"),
        ]
    )

    run(client, [], [echo_tool(), echo_tool("shout")])

    second_messages = client.requests[1]["messages"]
    assert second_messages[-1] == {
        "role": "user",
        "content": [
            {"type": "tool_result", "tool_use_id": "toolu_1", "content": "echo: a"},
            {"type": "tool_result", "tool_use_id": "toolu_2", "content": "shout: b"},
        ],
    }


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

    reply = run(client, messages, [echo_tool()], max_turns=3)

    assert len(client.requests) == 3
    assert reply.stop_reason == "tool_use"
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
            "input_schema": tool.input_schema,
        }
    ]
    assert "tools" not in without_tools.requests[0]


def test_turn_cap_below_one_raises_before_touching_messages() -> None:
    client = FakeClient([])
    messages: list[MessageParam] = []

    with pytest.raises(ValueError, match="max_turns"):
        run(client, messages, max_turns=0)

    assert messages == []
    assert client.requests == []
