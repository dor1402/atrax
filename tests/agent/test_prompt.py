from datetime import date
from pathlib import Path

from atrax.agent.prompt import system_prompt


def test_includes_folder_os_and_date(tmp_path: Path) -> None:
    text = system_prompt(cwd=tmp_path, os_name="TestOS 1.0", today=date(2026, 12, 17))

    assert str(tmp_path) in text
    assert "TestOS 1.0" in text
    assert "2026-12-17" in text
