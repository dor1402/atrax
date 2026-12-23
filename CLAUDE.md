# Atrax

Our own Python agent harness on the Claude API, built to learn how agents work. What it is and
how to run it: [README.md](README.md). Design:
[How a Python AI harness works](https://linear.app/dorantula/document/how-a-python-ai-harness-works-bf7fcd6b3577).
This file holds the rules for changing the code.

## Layout

The code has three layers, one folder each:

| Folder | Layer | Holds |
|---|---|---|
| `src/atrax/cli/` | Talks to the user | `repl.py`: the `atrax` command and the REPL. Later: display, slash commands, flags |
| `src/atrax/agent/` | Builds and runs the conversation | `loop.py`: the core loop. `settings.py`: the model settings, `Settings`. `prompt.py`: the system prompt. Later: sessions, compaction, subagents |
| `src/atrax/tools/` | What the model can do | `__init__.py`: the tool contract (`Tool`, `ToolInput`, `tool_param`, `run_tools`). One module per tool or family of tools beside it, like `files.py` or `bash.py` |

| Path | Holds |
|---|---|
| `tests/<layer>/test_<module>.py` | Tests for `src/atrax/<layer>/<module>.py` |
| `tests/fakes/` | Test doubles: `FakeClient` in `client.py`, the reply builders in `replies.py`, fake tools and `call_tool` in `tools.py`. Tests import them from `tests.fakes` |
| `docs/decisions/<layer>.md` | That layer's design decisions, with the reason for each. Read the file for the layer you change before you change it |

A new module goes in the folder of its layer. An area that fits no layer, like permissions or
the sandbox, gets its own folder and its own `docs/decisions/<area>.md`. So does any new
top-level folder. Record a decision there only when it is hard to reverse or would surprise a
new reader, and not when this file, ruff or CI already enforce it.

## Rules

1. **Imports go one way: `cli`, then `agent`, then `tools`.** `tools` never imports `agent` or
   `cli`. `agent` never imports `cli`. `agent/prompt.py` imports no other atrax module.
2. **Only `cli` talks to the user.** Other layers return values or call a callback that `cli`
   passes in. A tool that must ask the user, like a yes or no before a command, takes that
   callback as a parameter.
3. **`tools/__init__.py` never imports a tool module.** `cli` builds the list of tools it
   passes to the loop.
4. **Only `cli` reads the clock, the working folder and the platform.** It passes them in as
   parameters, so the other layers stay testable.
5. **`messages` is append-only.** Append each reply's whole `content`. Never edit or drop an
   old message.
6. **Tests never call the API.** They use `FakeClient`. Live checks are run by hand.
7. **Keep files and functions small.** A `.py` file under `src/` stays within 500 lines, and a
   function has at most 8 branches (ruff `PLR0912`). Split a module before it reaches the cap.
8. **Every test must be able to fail on a change to our own code.** Do not test the standard
   library or the SDK, and do not pin wording.
9. **Share setup that is truly the same.** When tests repeat the same setup, move it to a
   fixture in that file, or to `tests/fakes/` when several files need it. Agents copy what they
   find, so clean up small repeats in the PR that adds them.

## Checks

CI runs the same four commands, then fails if any `.py` file under `src/` is over 500 lines:

```bash
uv sync --locked
uv run ruff check
uv run ruff format --check
uv run pytest
```
