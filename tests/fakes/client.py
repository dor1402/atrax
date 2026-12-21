import copy

from anthropic.types import Message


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
        self.api_key: str | None = "fake-key"
        self.auth_token: str | None = None
        self.credentials: object | None = None

    @property
    def requests(self) -> list[dict[str, object]]:
        return self.messages.requests
