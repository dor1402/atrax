from collections.abc import Callable
from pathlib import Path

import pytest

from atrax.tools import Tool, ToolError
from atrax.tools.files import WriteFileInput, list_files, read_file, write_file
from tests.fakes import call_tool


@pytest.fixture
def root(tmp_path: Path) -> Path:
    folder = tmp_path / "root"
    folder.mkdir()
    return folder


def error_without_path(tool: Tool, tool_input: dict[str, object]) -> str:
    result = call_tool(tool, tool_input)
    assert result["is_error"] is True
    return result["content"].replace(str(tool_input["path"]), "")


def test_list_files_sorted_with_folder_slash(tmp_path: Path) -> None:
    (tmp_path / "b.txt").write_text("b")
    (tmp_path / "a").mkdir()
    (tmp_path / "c.py").write_text("c")
    (tmp_path / "a" / "inner.txt").write_text("x")

    result = call_tool(list_files(tmp_path), {})

    assert result["content"] == "a/\nb.txt\nc.py"
    assert "is_error" not in result


def test_list_files_empty_folder(tmp_path: Path) -> None:
    (tmp_path / "empty").mkdir()

    assert call_tool(list_files(tmp_path), {"path": "empty"})["content"] == "(empty folder)"


def test_list_files_tells_a_file_from_a_missing_folder(root: Path) -> None:
    (root / "notes.txt").write_text("x")

    errors = [
        error_without_path(list_files(root), {"path": path})
        for path in ["notes.txt", "missing.txt", "../outside"]
    ]

    assert len(set(errors)) == 3


def test_read_file_returns_text(tmp_path: Path) -> None:
    (tmp_path / "notes.txt").write_text("héllo\nworld", encoding="utf-8")

    result = call_tool(read_file(tmp_path), {"path": "notes.txt"})

    assert result["content"] == "héllo\nworld"
    assert "is_error" not in result


def test_read_file_keeps_crlf_line_endings(tmp_path: Path) -> None:
    (tmp_path / "script.bat").write_bytes(b"echo a\r\necho b\r\n")

    result = call_tool(read_file(tmp_path), {"path": "script.bat"})

    assert result["content"] == "echo a\r\necho b\r\n"


def test_read_missing_file_is_error(tmp_path: Path) -> None:
    result = call_tool(read_file(tmp_path), {"path": "missing.txt"})

    assert result["is_error"] is True
    assert "missing.txt" in result["content"]


def test_read_file_tells_a_folder_from_a_missing_file(root: Path) -> None:
    (root / "src").mkdir()
    (root / "logo.png").write_bytes(b"\xff\xfe\x00")

    errors = [
        error_without_path(read_file(root), {"path": path})
        for path in ["src", "missing.txt", "logo.png", "../outside"]
    ]

    assert len(set(errors)) == 4


def test_write_file_creates_parent_folders(tmp_path: Path) -> None:
    result = call_tool(write_file(tmp_path), {"path": "a/b/c.txt", "content": "héllo"})

    assert (tmp_path / "a" / "b" / "c.txt").read_text(encoding="utf-8") == "héllo"
    assert result["content"] == "Wrote 5 characters to a/b/c.txt"
    assert "is_error" not in result


def test_write_file_overwrites(tmp_path: Path) -> None:
    (tmp_path / "f.txt").write_text("old content")

    call_tool(write_file(tmp_path), {"path": "f.txt", "content": "new"})

    assert (tmp_path / "f.txt").read_text() == "new"


def test_write_file_on_a_folder_says_so(root: Path) -> None:
    (root / "src").mkdir()
    tool = write_file(root)

    with pytest.raises(ToolError):
        tool.run(WriteFileInput(path="src", content="x"))
    errors = [
        error_without_path(tool, {"path": path, "content": "x"})
        for path in ["src", ".git/config", "../outside"]
    ]

    assert len(set(errors)) == 3
    assert list((root / "src").iterdir()) == []


@pytest.mark.parametrize("path", [".git", "../outside"])
def test_write_file_checks_the_path_before_the_folder(root: Path, path: str) -> None:
    tool_input = {"path": path, "content": "x"}
    error_without_folder = error_without_path(write_file(root), tool_input)
    (root / path).mkdir()

    assert error_without_path(write_file(root), tool_input) == error_without_folder


@pytest.mark.parametrize("factory", [list_files, read_file, write_file])
@pytest.mark.parametrize("outside", ["relative", "absolute"])
def test_path_outside_root_is_refused(
    tmp_path: Path, root: Path, factory: Callable[[Path], Tool], outside: str
) -> None:
    target = tmp_path / "x"
    if factory is list_files:
        target.mkdir()
        (target / "hidden.txt").write_text("")
    else:
        target.write_text("hidden contents")
    path = "../x" if outside == "relative" else str(target)
    tool_input = {"path": path, "content": "pwned"} if factory is write_file else {"path": path}

    result = call_tool(factory(root), tool_input)

    assert result["is_error"] is True
    assert "hidden" not in result["content"]
    if factory is write_file:
        assert target.read_text() == "hidden contents"


def test_symlink_out_of_root_is_refused(tmp_path: Path, root: Path) -> None:
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "secret.txt").write_text("hidden contents")
    (root / "link").symlink_to(outside)

    read = call_tool(read_file(root), {"path": "link/secret.txt"})
    write = call_tool(write_file(root), {"path": "link/new.txt", "content": "x"})

    assert read["is_error"] is True
    assert "hidden contents" not in read["content"]
    assert write["is_error"] is True
    assert not (outside / "new.txt").exists()


@pytest.mark.parametrize("path", [".git/config", "sub/.git/hooks/pre-commit", ".GIT/config"])
def test_write_inside_git_folder_is_refused(tmp_path: Path, path: str) -> None:
    result = call_tool(write_file(tmp_path), {"path": path, "content": "x"})

    assert result["is_error"] is True
    assert list(tmp_path.iterdir()) == []


def test_write_through_symlink_to_git_folder_is_refused(tmp_path: Path) -> None:
    (tmp_path / ".git").mkdir()
    (tmp_path / "link").symlink_to(tmp_path / ".git")

    result = call_tool(write_file(tmp_path), {"path": "link/config", "content": "x"})

    assert result["is_error"] is True
    assert list((tmp_path / ".git").iterdir()) == []


def test_write_through_symlinked_git_folder_is_refused(tmp_path: Path) -> None:
    (tmp_path / "gitdata").mkdir()
    (tmp_path / ".git").symlink_to(tmp_path / "gitdata")

    result = call_tool(write_file(tmp_path), {"path": ".git/config", "content": "x"})

    assert result["is_error"] is True
    assert list((tmp_path / "gitdata").iterdir()) == []


def test_write_by_absolute_path_works_when_root_is_below_a_git_folder(tmp_path: Path) -> None:
    root = tmp_path / ".git" / "root"
    root.mkdir(parents=True)

    call_tool(write_file(root), {"path": str(root / "f.txt"), "content": "x"})

    assert (root / "f.txt").read_text() == "x"


def test_extra_input_field_is_error(tmp_path: Path) -> None:
    (tmp_path / "f.txt").write_text("x")

    result = call_tool(read_file(tmp_path), {"path": "f.txt", "limit": 10})

    assert result["is_error"] is True
    assert read_file(tmp_path).input_model.model_json_schema()["additionalProperties"] is False
