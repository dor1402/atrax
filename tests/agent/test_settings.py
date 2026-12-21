import pytest

from atrax.agent.settings import Settings


def test_turn_cap_below_one_raises() -> None:
    with pytest.raises(ValueError, match="max_turns"):
        Settings(max_turns=0)
