import copy

from anthropic.types import Message, StopReason


class FakeMessages:
    def __init__(self, script: list[Message | Exception]) -> None:
        self.script = list(script)
        self.scripted_calls = len(script)
        self.requests: list[dict[str, object]] = []

    def create(self, **kwargs: object) -> Message:
        self.requests.append(copy.deepcopy(kwargs))
        if not self.script:
            raise AssertionError(
                f"FakeClient was scripted for {self.scripted_calls} calls, "
                f"got call {len(self.requests)}"
            )
        item = self.script.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


class FakeClient:
    def __init__(self, script: list[Message | Exception]) -> None:
        self.messages = FakeMessages(script)

    @property
    def requests(self) -> list[dict[str, object]]:
        return self.messages.requests


def text_reply(
    text: str,
    *,
    thinking: str | None = None,
    input_tokens: int = 10,
    output_tokens: int = 5,
) -> Message:
    content: list[dict[str, object]] = []
    if thinking is not None:
        content.append({"type": "thinking", "thinking": thinking, "signature": "fake-signature"})
    content.append({"type": "text", "text": text})
    return _reply(content, "end_turn", input_tokens, output_tokens)


def tool_reply(
    calls: list[tuple[str, str, dict[str, object]]],
    *,
    input_tokens: int = 10,
    output_tokens: int = 5,
) -> Message:
    content: list[dict[str, object]] = [
        {"type": "tool_use", "id": tool_use_id, "name": name, "input": tool_input}
        for tool_use_id, name, tool_input in calls
    ]
    return _reply(content, "tool_use", input_tokens, output_tokens)


def _reply(
    content: list[dict[str, object]], stop_reason: StopReason, input_tokens: int, output_tokens: int
) -> Message:
    return Message.model_validate(
        {
            "id": "msg_fake",
            "type": "message",
            "role": "assistant",
            "model": "claude-opus-5-5",
            "content": content,
            "stop_reason": stop_reason,
            "stop_sequence": None,
            "usage": {"input_tokens": input_tokens, "output_tokens": output_tokens},
        }
    )
