from collections.abc import Callable
from pathlib import Path

import pytest
from anthropic.types import ToolResultBlockParam

from atrax.tools import Tool, run_tools
from atrax.tools.files import list_files, read_file, write_file
from tests.fakes import tool_reply


def _run(tool: Tool, tool_input: dict[str, object]) -> ToolResultBlockParam:
    [result] = run_tools(tool_reply([("toolu_1", tool.name, tool_input)]).content, [tool])
    return result


def test_list_files_sorted_with_folder_slash(tmp_path: Path) -> None:
    (tmp_path / "b.txt").write_text("b")
    (tmp_path / "a").mkdir()
    (tmp_path / "c.py").write_text("c")
    (tmp_path / "a" / "inner.txt").write_text("x")

    result = _run(list_files(tmp_path), {})

    assert result["content"] == "a/\nb.txt\nc.py"
    assert "is_error" not in result


def test_list_files_empty_folder(tmp_path: Path) -> None:
    (tmp_path / "empty").mkdir()

    assert _run(list_files(tmp_path), {"path": "empty"})["content"] == "(empty folder)"


@pytest.mark.parametrize("path", ["missing", "file.txt"])
def test_list_files_on_missing_or_file_is_error(tmp_path: Path, path: str) -> None:
    (tmp_path / "file.txt").write_text("x")

    assert _run(list_files(tmp_path), {"path": path})["is_error"] is True


def test_read_file_returns_text(tmp_path: Path) -> None:
    (tmp_path / "notes.txt").write_text("héllo\nworld", encoding="utf-8")

    result = _run(read_file(tmp_path), {"path": "notes.txt"})

    assert result["content"] == "héllo\nworld"
    assert "is_error" not in result


def test_read_missing_file_is_error(tmp_path: Path) -> None:
    result = _run(read_file(tmp_path), {"path": "missing.txt"})

    assert result["is_error"] is True
    assert "missing.txt" in result["content"]


@pytest.mark.parametrize("path", ["folder", "binary.bin"])
def test_read_folder_or_non_utf8_is_error(tmp_path: Path, path: str) -> None:
    (tmp_path / "folder").mkdir()
    (tmp_path / "binary.bin").write_bytes(b"\xff\xfe\x00")

    result = _run(read_file(tmp_path), {"path": path})

    assert result["is_error"] is True
    assert "failed" not in result["content"]


def test_write_file_creates_parent_folders(tmp_path: Path) -> None:
    result = _run(write_file(tmp_path), {"path": "a/b/c.txt", "content": "héllo"})

    assert (tmp_path / "a" / "b" / "c.txt").read_text(encoding="utf-8") == "héllo"
    assert "5" in result["content"]
    assert "is_error" not in result


def test_write_file_overwrites(tmp_path: Path) -> None:
    (tmp_path / "f.txt").write_text("old content")

    _run(write_file(tmp_path), {"path": "f.txt", "content": "new"})

    assert (tmp_path / "f.txt").read_text() == "new"


@pytest.mark.parametrize("factory", [list_files, read_file, write_file])
@pytest.mark.parametrize("outside", ["relative", "absolute"])
def test_path_outside_root_is_refused(
    tmp_path: Path, factory: Callable[[Path], Tool], outside: str
) -> None:
    root = tmp_path / "root"
    root.mkdir()
    target = tmp_path / "x"
    path = "../x" if outside == "relative" else str(target)

    result = _run(
        factory(root),
        {"path": path, "content": "pwned"} if factory is write_file else {"path": path},
    )

    assert result["is_error"] is True
    assert "outside" in result["content"]
    assert not target.exists()


def test_symlink_out_of_root_is_refused(tmp_path: Path) -> None:
    root = tmp_path / "root"
    root.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "secret.txt").write_text("hidden contents")
    (root / "link").symlink_to(outside)

    read = _run(read_file(root), {"path": "link/secret.txt"})
    write = _run(write_file(root), {"path": "link/new.txt", "content": "x"})

    assert read["is_error"] is True
    assert "hidden contents" not in read["content"]
    assert write["is_error"] is True
    assert not (outside / "new.txt").exists()


def test_extra_input_field_is_error(tmp_path: Path) -> None:
    (tmp_path / "f.txt").write_text("x")

    result = _run(read_file(tmp_path), {"path": "f.txt", "limit": 10})

    assert result["is_error"] is True
    assert "limit" in result["content"]
    assert read_file(tmp_path).input_model.model_json_schema()["additionalProperties"] is False
