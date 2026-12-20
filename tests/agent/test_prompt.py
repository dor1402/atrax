from datetime import date
from pathlib import Path

from atrax.agent.prompt import system_prompt

TODAY = date(2026, 12, 17)


def test_says_who_it_is(tmp_path: Path) -> None:
    text = system_prompt(cwd=tmp_path, os_name="TestOS 1.0", today=TODAY)

    assert "Atrax" in text
    assert "coding and terminal assistant" in text


def test_includes_folder_os_and_date(tmp_path: Path) -> None:
    text = system_prompt(cwd=tmp_path, os_name="TestOS 1.0", today=TODAY)

    assert str(tmp_path) in text
    assert "TestOS 1.0" in text
    assert "2026-12-17" in text


def test_same_inputs_same_text(tmp_path: Path) -> None:
    first = system_prompt(cwd=tmp_path, os_name="TestOS 1.0", today=TODAY)
    second = system_prompt(cwd=tmp_path, os_name="TestOS 1.0", today=TODAY)

    assert first == second
