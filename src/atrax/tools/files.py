from pathlib import Path

from atrax.tools import Tool, ToolError, ToolInput


class ListFilesInput(ToolInput):
    path: str = "."


class ReadFileInput(ToolInput):
    path: str


class WriteFileInput(ToolInput):
    path: str
    content: str


def resolve_inside(root: Path, path: str) -> Path:
    resolved_root = root.resolve()
    resolved = (resolved_root / path).resolve()
    if not resolved.is_relative_to(resolved_root):
        raise ToolError(f"Path is outside the project folder: {path}")
    return resolved


def is_in_git_folder(root: Path, path: Path) -> bool:
    return any(
        folder.name.casefold() == ".git" and folder.parent.resolve().is_relative_to(root.resolve())
        for folder in (path, *path.parents)
    )


def refuse_folder(file: Path, path: str) -> None:
    if file.is_dir():
        raise ToolError(f"Is a folder, not a file: {path}")


def list_files(root: Path) -> Tool[ListFilesInput]:
    def run(tool_input: ListFilesInput) -> str:
        folder = resolve_inside(root, tool_input.path)
        if not folder.exists():
            raise ToolError(f"No such folder: {tool_input.path}")
        if not folder.is_dir():
            raise ToolError(f"Not a folder: {tool_input.path}")
        entries = sorted(
            f"{entry.name}/" if entry.is_dir() else entry.name for entry in folder.iterdir()
        )
        return "\n".join(entries) or "(empty folder)"

    return Tool(
        name="list_files",
        description=(
            "Lists the entries of one folder in the project, without going into subfolders. "
            "Use it to see what files exist before reading or writing them. "
            "Returns one entry per line, sorted, with folders ending in '/'. "
            "The path is relative to the project folder and defaults to the project folder."
        ),
        input_model=ListFilesInput,
        run=run,
    )


def read_file(root: Path) -> Tool[ReadFileInput]:
    def run(tool_input: ReadFileInput) -> str:
        file = resolve_inside(root, tool_input.path)
        refuse_folder(file, tool_input.path)
        if not file.is_file():
            raise ToolError(f"No such file: {tool_input.path}")
        try:
            return file.read_bytes().decode("utf-8")
        except UnicodeDecodeError as error:
            raise ToolError(f"Not a UTF-8 text file: {tool_input.path}") from error

    return Tool(
        name="read_file",
        description=(
            "Reads one text file in the project. "
            "Use it to look at a file's contents before you change or explain it. "
            "Returns the whole file as UTF-8 text. "
            "The path is relative to the project folder."
        ),
        input_model=ReadFileInput,
        run=run,
    )


def write_file(root: Path) -> Tool[WriteFileInput]:
    def run(tool_input: WriteFileInput) -> str:
        file = resolve_inside(root, tool_input.path)
        if is_in_git_folder(root, file) or is_in_git_folder(root, root / tool_input.path):
            raise ToolError(f"Writing inside a .git folder is not allowed: {tool_input.path}")
        refuse_folder(file, tool_input.path)
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(tool_input.content, encoding="utf-8", newline="")
        return f"Wrote {len(tool_input.content)} characters to {tool_input.path}"

    return Tool(
        name="write_file",
        description=(
            "Writes text to one file in the project, creating missing folders and "
            "replacing the file if it exists. "
            "Use it to create a file or to replace a file's whole contents. "
            "Returns how many characters were written and where. "
            "The path is relative to the project folder."
        ),
        input_model=WriteFileInput,
        run=run,
    )
