import pytest

from tests.fakes import FakeClient, text_reply, tool_reply


def test_create_returns_script_in_order() -> None:
    first = text_reply("first")
    second = text_reply("second")
    client = FakeClient([first, second])

    assert client.messages.create(messages=[]) is first
    assert client.messages.create(messages=[]) is second


def test_create_raises_scripted_exception() -> None:
    client = FakeClient([ValueError("boom")])

    with pytest.raises(ValueError, match="boom"):
        client.messages.create(messages=[])


def test_create_fails_when_script_runs_out() -> None:
    client = FakeClient([text_reply("one"), text_reply("two")])
    client.messages.create(messages=[])
    client.messages.create(messages=[])

    with pytest.raises(AssertionError, match="scripted for 2 calls"):
        client.messages.create(messages=[])


def test_requests_are_snapshots() -> None:
    client = FakeClient([text_reply("hi")])
    messages = [{"role": "user", "content": "hello"}]

    client.messages.create(model="claude-opus-5-5", messages=messages)
    messages.append({"role": "assistant", "content": "hi"})

    assert client.requests[0]["messages"] == [{"role": "user", "content": "hello"}]


def test_text_reply_with_thinking() -> None:
    reply = text_reply("answer", thinking="let me think", input_tokens=42, output_tokens=7)

    assert [block.type for block in reply.content] == ["thinking", "text"]
    assert reply.content[0].thinking == "let me think"
    assert reply.content[1].text == "answer"
    assert reply.stop_reason == "end_turn"
    assert reply.usage.input_tokens == 42
    assert reply.usage.output_tokens == 7


def test_tool_reply_builds_tool_use_blocks() -> None:
    reply = tool_reply([("toolu_1", "read", {"path": "a.txt"}), ("toolu_2", "list", {"dir": "."})])

    assert [(block.type, block.id, block.name, block.input) for block in reply.content] == [
        ("tool_use", "toolu_1", "read", {"path": "a.txt"}),
        ("tool_use", "toolu_2", "list", {"dir": "."}),
    ]
    assert reply.stop_reason == "tool_use"
