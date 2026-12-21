# DOR-6 Core loop and REPL

Linear: DOR-6 https://linear.app/dorantula/issue/DOR-6/epic-core-loop-and-repl. Written 2026-12-17. Speed: fast, none.

## Scope

Turns the empty `atrax` repo into a uv Python project with the harness's heart: a loop that
sends the conversation to the model, runs the tools it asks for, sends the results back, and
stops on an answer or after 25 turns. Around it: a fixed system prompt (job, folder, OS, date),
and an `atrax` command with a `> ` prompt that prints each turn's tokens, until `/exit` or
Ctrl-D. All in `atrax/`. Design source: the Linear doc "How a Python AI harness works".

Not ours:
- The four tools, catching tool exceptions as `is_error`, printing tool calls: DOR-7.
- Streaming, the `max_tokens`, `pause_turn` and `refusal` stop reasons, Ctrl-C, retry notices: DOR-8.
- `/clear`, model and effort flags, prompt caching, cost, loading `AGENTS.md`: DOR-10.
- A shared richer fake client, evals, transcripts: DOR-11.
- Saving and resuming sessions: DOR-15.

## Tasks

| Id | Task | Linear | Owns | In scope | Deferred, to whom | Waits for | Done when | Status |
|---|---|---|---|---|---|---|---|---|
| T1 | Project setup and fake client | DOR-20 | `pyproject.toml`, `uv.lock`, `.python-version`, `src/atrax/__init__.py`, `src/atrax/agent/__init__.py`, `tests/__init__.py`, `tests/agent/__init__.py`, `tests/fakes/__init__.py`, `tests/fakes/client.py`, `tests/fakes/replies.py`, `tests/test_fakes.py`, `.github/workflows/ci.yml`, `README.md` (Develop section), `CLAUDE.md` | uv project (`anthropic`; dev: pytest, ruff), ruff and pytest config, CI, `FakeClient` with reply builders, `CLAUDE.md` with the layout and rules (D7) | entry point, to T4 | - | `uv sync --locked && uv run ruff check && uv run ruff format --check && uv run pytest` passes, and CI is green on the PR | merged |
| T2 | Core loop | DOR-21 | `src/atrax/agent/loop.py`, `src/atrax/agent/settings.py`, `src/atrax/tools/__init__.py`, `tests/agent/test_loop.py` | `Tool`, `run_tools`, `run_prompt`, the turn cap, `on_turn` | tool exceptions, to DOR-7; other stop reasons, to DOR-8 | T1 | `uv run pytest tests/agent/test_loop.py`: end turn, parallel tool round trip, unknown tool and the turn cap pass | merged |
| T3 | System prompt | DOR-22 | `src/atrax/agent/prompt.py`, `tests/agent/test_prompt.py` | `system_prompt(cwd, os_name, today)` | tool guidance, to DOR-7; `AGENTS.md`, to DOR-10 | T1 | `uv run pytest tests/agent/test_prompt.py` passes | merged |
| T4 | REPL and token line | DOR-23 | `src/atrax/cli/__init__.py`, `src/atrax/cli/repl.py`, `tests/cli/__init__.py`, `tests/cli/test_repl.py`, `pyproject.toml` (`[project.scripts]` only), `README.md` (Run section), `CLAUDE.md` (rule 8 and the `tests/fakes/` row) | `atrax` command, `/exit`, Ctrl-D, usage line, answer text, cap notice, API error line | Ctrl-C, to DOR-8; `/clear` and flags, to DOR-10; tool printing, to DOR-7 | T2, T3 | `uv run pytest` passes; `printf '/exit\n' \| uv run atrax` exits 0; the developer's live smoke shows an answer and a usage line | merged |

Stages: T1 alone, then T2 and T3 at the same time, then T4. Longest chain: T1, T2, T4.

## Decisions that bind every task

1. **The layout and rules in `CLAUDE.md` bind (D6, D7).** T1 commits the architect's draft at `docs/epics/DOR-6-core-loop-and-repl/T1/CLAUDE.md` word for word. Until it merges, read the draft. uv, Python 3.12 or later. `anthropic` is the only runtime dependency; `pytest` and `ruff` are the `dev` group. Add nothing else.
2. **API settings from the design doc, held in `Settings` (D17).** `claude-opus-5-5`, `max_tokens` 16000, `max_turns` 25, no streaming. Never send `thinking`, `tool_choice` or `stream`. No `output_config`: effort stays at the default until DOR-10 adds flags.
3. **`messages` is append-only.** Append the whole `reply.content`, thinking and tool_use blocks included. Never edit or drop an old message. All tool results of a turn go in one user message, in the order of the tool_use blocks.
4. **The loop goes on only on `stop_reason == "tool_use"`.** Any other stop reason ends the prompt. DOR-8 handles the others.
5. **The turn cap is 25 (`Settings.max_turns`).** When the cap hits, the loop has already appended that turn's tool results, so the next prompt is valid. The REPL tells the user it stopped.
6. **The loop never prints.** It hands each reply to `on_turn`; the REPL prints. DOR-7 and DOR-8 add their output in the same place.
7. **An unknown tool name returns an `is_error` tool result.** It never raises. Tool exceptions are DOR-7's.
8. **Tests never call the API.** They use `FakeClient` from `tests/fakes/` (D10), which returns real `anthropic.types.Message` objects. Live calls cost money and need a sign-in, so only the developer runs them.
9. **The system prompt is built once per session.** The cwd, OS and date are parameters, read once at REPL start. No clock or platform read inside logic.
10. **No personal account setup in repo files (D9).** The `gh` account setting each task needs comes in its brief, never in `CLAUDE.md`, `EPIC.md` or code.
11. **Checks:** `uv sync --locked`, `uv run ruff check`, `uv run ruff format --check`, `uv run pytest`. CI runs the same four, plus a step that fails when a `.py` file under `src/` is over 500 lines (D12). Ruff lints with `E`, `F`, `I`, `UP`, `B`, `SIM`, `C4`, `RUF`, `PT` and `PLR0912` at 8 branches (D11, D12).

## Names

- `turn`: one model call, plus running the tools it asked for. The cap counts turns. Design doc word.
- `prompt`: one line the user types at the REPL. One prompt can take many turns. Design doc word.
- `system prompt`: the fixed instructions sent with every call. Function `system_prompt`. New.
- `messages`: the conversation list sent on every call. Design doc and SDK word.
- `reply`: the `anthropic.types.Message` one turn returns. New.
- `Tool`: a tool the harness runs: `name`, `description`, `input_schema`, `run`. New.
- `tool result`: a `tool_result` block answering one `tool_use` block. SDK word.
- `EndReason`: why a whole prompt ended: `ANSWERED` or `TURN_CAP` (DOR-8 adds more). Not the SDK's `StopReason`, which is one reply's. New (D21).
- `PromptResult`: what `run_prompt` returns: the last `reply` and its `end`. New (D21).
- `Settings`: the model settings the loop runs with: `model`, `max_tokens`, `max_turns` (the turn cap, 25). `cli` builds it. New (D17).
- `usage line`: the printed line with a turn's input and output tokens. New.
- `FakeClient`: the test double for `anthropic.Anthropic`. New.

## Open questions

None. The ruff and CI question is settled in D5.
