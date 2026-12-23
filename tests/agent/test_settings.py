import pytest

from atrax.agent.settings import Settings


def test_turn_cap_below_one_raises() -> None:
    with pytest.raises(ValueError, match="max_turns"):
        Settings(max_turns=0)


@pytest.mark.parametrize("bash_timeout", [0, -1.5])
def test_bash_timeout_must_be_positive(bash_timeout: float) -> None:
    with pytest.raises(ValueError, match="bash_timeout"):
        Settings(bash_timeout=bash_timeout)
