from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    model: str = "claude-opus-5-5"
    max_tokens: int = 16_000
    max_turns: int = 25
    bash_timeout: float = 30.0

    def __post_init__(self) -> None:
        if self.max_turns < 1:
            raise ValueError(f"max_turns must be at least 1, got {self.max_turns}")
        if self.bash_timeout <= 0:
            raise ValueError(f"bash_timeout must be above 0, got {self.bash_timeout}")
