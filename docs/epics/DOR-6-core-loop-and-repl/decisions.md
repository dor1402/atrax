# DOR-6 decisions

**D1** · 4 tasks, split at setup, loop, system prompt and REPL

- Date: 2026-12-17. Asked by architect. Ruled by architect.
- Question: How is the epic split?
- Ruling: T1 project setup and fake client; then T2 core loop and T3 system prompt at the same time; then T4 REPL and token line.
- Reason: The repo is empty, so every task needs the uv project first. The fake client is shared by T2 and T4 tests, so it goes in T1. The loop and the system prompt do not touch each other and run in parallel. The REPL wires both, so it comes last.

**D2** · The loop takes `Tool` objects and never prints

- Date: 2026-12-17. Asked by architect. Ruled by architect.
- Question: What does DOR-7 plug its tools into, and where does output go?
- Ruling: `run_prompt(client, messages, prompt, *, system, tools, on_turn, max_turns)` takes a list of `Tool` (frozen dataclass: name, description, input_schema, run). It hands each reply to `on_turn`. Only the REPL prints.
- Reason: DOR-7 adds tools without touching the loop, and DOR-7 and DOR-8 add their output in one place. A loop with no printing is easy to test with the fake client.

**D3** · Unknown tool names return `is_error`; tool exceptions wait for DOR-7

- Date: 2026-12-17. Asked by architect. Ruled by architect.
- Question: What does the loop do with a tool_use it cannot run?
- Ruling: A name not in `tools` gets a tool result `Unknown tool: <name>` with `is_error` true. Catching exceptions a tool raises is DOR-7's.
- Reason: Every tool_use needs a tool result or the next call fails. DOR-7's scope names tool failures explicitly.

**D4** · An API error during a prompt prints one line and keeps the session

- Date: 2026-12-17. Asked by architect. Ruled by architect.
- Question: What does the REPL do when the API call fails (no sign-in, network)?
- Ruling: It catches `anthropic.APIError`, prints `Error: <message>`, and shows `> ` again with the same `messages`.
- Reason: Without it, a typo in the sign-in or a network blip loses the whole conversation. `messages` stays valid, because it ends with a user message and the next prompt merges into it.

**D5** · T1 adds ruff and a GitHub Actions CI

- Date: 2026-12-17. Asked by architect. Ruled by developer.
- Question: The epic asks for pytest only. Does T1 also add ruff and CI?
- Ruling: Yes. CI runs `uv sync --locked`, `uv run ruff check`, `uv run ruff format --check` and `uv run pytest` on every push and pull request.
- Reason: Task sessions wait for green CI before they hand over a PR, and ruff keeps the style the same across tasks.

**D6** · The repo layout is set before T1, in `CLAUDE.md`

- Date: 2026-12-17. Asked by developer. Ruled by architect.
- Question: What is the repo's folder structure, for this epic and the ones after it?
- Ruling: src layout. Flat modules in `src/atrax/` (`cli.py`, `loop.py`, `prompt.py`), and one subpackage, `tools/`, whose `__init__.py` holds the tool contract and one module per tool beside it. Tests mirror `src/`. Imports go `cli`, then `loop`, then `tools`. Only `cli.py` talks to the user and reads the clock, cwd and platform. The draft is `docs/epics/DOR-6-core-loop-and-repl/T1/CLAUDE.md`; T1 commits it word for word.
- Reason: Every later epic adds tools (DOR-7, DOR-9, DOR-12, DOR-17, DOR-18), so tools get their own folder now, and the loop never changes when a tool is added. Everything else stays flat until an area has several modules of one kind. Keeping I/O in `cli.py` keeps the loop, the prompt and the tools testable with no terminal.

**D7** · Three layer folders: `cli/`, `agent/`, `tools/`. Replaces D6's flat modules

- Date: 2026-12-17. Asked by developer. Ruled by developer.
- Question: Why not a folder for each part of the harness, in case each part grows?
- Ruling: One folder per layer. `src/atrax/cli/` (`repl.py`), `src/atrax/agent/` (`loop.py`, `prompt.py`), `src/atrax/tools/` (`__init__.py` holds the tool contract, one module per tool beside it). Imports go `cli`, then `agent`, then `tools`. Tests mirror the folders. T1 makes the empty `agent/` packages, since T2 and T3 both add files there at the same time. The rest of D6 stands.
- Reason: The roadmap already shows each layer growing: `cli` in DOR-7, 8, 10, 13, 14 and 15, `agent` in DOR-8, 15 and 16. Moving files later would clash with every open PR, because tasks run in parallel. A folder per file, like `loop/loop.py`, was turned down: it adds nesting and gains nothing, and the prompt stays one to three small files.

**D8** · T1 pins `astral-sh/setup-uv` to a full tag

- Date: 2026-12-17. Asked by T1 session. Ruled by architect.
- Question: The intent said to pin a major version, but `setup-uv` has no major tag. Is the full tag `v10.4.2` OK?
- Ruling: Yes. Keep `v10.4.2`. Bump it by hand when a new release is needed.
- Reason: A major tag that does not exist breaks CI. The full tag is the only pin that works.

**D9** · No personal account setup in repo files

- Date: 2026-12-17. Asked by developer, in the T1 session. Ruled by developer.
- Question: Should `CLAUDE.md` hold the GitHub account and `gh` token setup?
- Ruling: No. T1 dropped the "GitHub" section from `CLAUDE.md` in PR #1 (commit 1930153). The draft and `EPIC.md` drop it too. Task briefs carry the `gh` account setting instead.
- Reason: It is one person's machine setup, and others will contribute to the repo.

**D10** · The test doubles become a `tests/fakes/` package, split by concern

- Date: 2026-12-20. Asked by developer, through the T1 session. Ruled by architect.
- Question: Should `tests/fakes.py` become a `tests/fakes/` package with one file per class now, or a `tests/helpers/` folder?
- Ruling: A `tests/fakes/` package, in T1's PR #1. `client.py` holds `FakeClient` and `FakeMessages`. `replies.py` holds `text_reply`, `tool_reply` and `_reply`. `__init__.py` re-exports the three public names, so tests keep `from tests.fakes import ...`. Not one file per class: `FakeMessages` only exists inside `FakeClient`. No `tests/helpers/`: "fakes" says what is inside, "helpers" does not. Tests for the fakes stay in `tests/test_fakes.py`.
- Reason: Same logic as D7. The roadmap grows the test doubles: a fake stream and replies for every stop reason (DOR-8), a fake that checks the conversation is valid (DOR-11). Splitting later would clash with those epics' parallel PRs. Splitting by concern now costs one small change to an open PR.

**D11** · Ruff also lints with SIM, C4, RUF and PT

- Date: 2026-12-20. Asked by developer, in the T1 session. Ruled by developer.
- Question: Should ruff check more than `E`, `F`, `I`, `UP` and `B`?
- Ruling: Yes. `[tool.ruff.lint] select` is `["E", "F", "I", "UP", "B", "SIM", "C4", "RUF", "PT"]`, in PR #1 (commit 07db50f). T2 to T4 must pass them too. A file-length limit is not part of this ruling: ruff has no such rule.
- Reason: Stricter lint from the first commit, so later tasks build on clean code.

**D12** · Size caps: 500 lines per app file, 8 branches per function. CI trigger stays

- Date: 2026-12-20. Asked by developer, in the T1 session and here. Ruled by developer.
- Question: Should CI cap file and function size? Should CI run only on pull requests and `main` to save Actions minutes?
- Ruling: Yes to both caps, in PR #1 (commit a97798d). A CI step fails when any `.py` file under `src/` is over 500 lines; tests are not capped. Ruff's `PLR0912` with `max-branches = 8` caps branches per function, tests included. The CI trigger stays on every push and every pull request.
- Reason: Small files and functions keep each later task easy to review. The extra Actions minutes are well inside the free allowance.

**D13** · T2 rejects `max_turns` below 1 and tests the tool contract on its own

- Date: 2026-12-20. Asked by T2 session (round 1 review findings). Ruled by architect.
- Question: T2 added two things the intent did not ask for. Do they stay?
- Ruling: Yes. `run_prompt` raises `ValueError` when `max_turns` is below 1, before it touches `messages`. `tests/tools/test_tools.py` (with `tests/tools/__init__.py`) tests `Tool`, `tool_param` and `run_tools` directly.
- Reason: With `max_turns=0` the loop crashed with `UnboundLocalError` and left the prompt in `messages`. The tool tests follow `CLAUDE.md`'s test layout for the `tools` layer.

**D14** · A test must be able to fail on a change to our code

- Date: 2026-12-20. Asked by developer, through the T3 session. Ruled by developer.
- Question: T3's intent asked for three tests. Two of them mostly test Python's f-string and `date.isoformat()`. Keep them?
- Ruling: No. T3 keeps only `test_includes_folder_os_and_date`, and drops `test_says_who_it_is` and `test_same_inputs_same_text`. No whole-text test. From here on, every named test must be able to fail on a change to our own code. Do not test the standard library or the SDK, and do not pin wording.
- Reason: `test_same_inputs_same_text` could never fail. `test_says_who_it_is` only pinned two phrases. The kept test fails if a parameter stops reaching the text or if the function reads the clock itself.

**D15** · Fake tools live in `tests/fakes/tools.py`

- Date: 2026-12-20. Asked by developer, in the T2 session. Ruled by developer.
- Question: Where does a test-only tool go?
- Ruling: In `tests/fakes/tools.py`, re-exported from `tests.fakes`. T2's PR #3 adds `echo_tool(name="echo")` there and drops its local copies. New fake tools go in that file.
- Reason: The fakes package (D10) is the one home for test doubles, and DOR-7 onward will need fake tools in many tests.

**D16** · D14 becomes `CLAUDE.md` rule 8, added by T4

- Date: 2026-12-20. Asked by architect. Ruled by developer.
- Question: Should D14 live in `CLAUDE.md`, where later epics' sessions read it?
- Ruling: Yes. T4 adds rule 8, "Every test must be able to fail on a change to our own code. Do not test the standard library or the SDK, and do not pin wording.", and adds `tools.py` to the `tests/fakes/` row (D15). T4 copies the architect's draft word for word.
- Reason: Rulings in `decisions.md` stay with this epic; `CLAUDE.md` is what every later session reads. T4 runs alone, so the edit clashes with nothing.

**D17** · Model settings move to a `Settings` dataclass. Amends D2 and D13

- Date: 2026-12-20. Asked by developer, through the T2 session. Ruled by architect.
- Question: `MODEL`, `MAX_TOKENS` and `MAX_TURNS` look like configuration. Where do they go?
- Ruling: A frozen dataclass `Settings` in `src/atrax/agent/settings.py`, with `model: str = "claude-opus-5-5"`, `max_tokens: int = 16_000` and `max_turns: int = 25`. The constants in `loop.py` go away. `run_prompt(client, messages, prompt, *, settings: Settings, system, tools, on_turn) -> Message` takes it as a required keyword, with no default. `Settings.__post_init__` raises `ValueError` when `max_turns` is below 1, in place of D13's check in `run_prompt`. `cli` builds `Settings()` and passes it in. No env, files or flags: DOR-10 fills `Settings` from them, in `cli`.
- Reason: The developer wants configuration in one place. A required argument keeps the loop from owning config (CLAUDE.md rules 2 and 4), and avoids ruff B008. It gives DOR-10 one object to fill.

**D18** · Pydantic for tool inputs is DOR-7's call

- Date: 2026-12-21. Asked by developer, through the T2 session. Ruled by architect.
- Question: Should tools define their input as a pydantic `BaseModel` (schema from `model_json_schema()`, input checked with `model_validate()`), and should `pydantic` become a direct dependency?
- Ruling: Not in DOR-6. DOR-7's planning decides it, when the first tools exist. PR #3 keeps `Tool` with `input_schema: dict[str, object]`, and `Settings` stays a frozen dataclass (D17). The architect's lean for DOR-7: yes for tool inputs, since `pydantic` already comes with `anthropic`, and changing `Tool` then touches only `tools/__init__.py` and its tests.
- Reason: DOR-6 has no real tool to shape the contract around. The change is still cheap in DOR-7, because only the loop calls `run_tools`.

**D19** · The path check for file tools is raised on DOR-7

- Date: 2026-12-21. Asked by developer. Ruled by developer.
- Question: DOR-7's `read_file` and `write_file` can reach any file until DOR-9 keeps paths inside the project folder. Skip live tests until then, or close the gap earlier?
- Ruling: Neither is decided in DOR-6. A comment on DOR-7 asks its planning to move the path check into DOR-7 (the architect's lean) or have `write_file` ask first until DOR-9. Skipping live tests was turned down.
- Reason: From DOR-7 on, every live run has the tools. The check is a few lines per tool, and live checks are worth more than avoiding them.

**D20** · T4 checks the sign-in before a prompt. Amends D4

- Date: 2026-12-21. Asked by T4 session (round 1 review finding). Ruled by architect.
- Question: With no sign-in, the SDK raises a plain `TypeError`, not an `APIError`, so D4's handler missed it and the REPL crashed. How is that handled?
- Ruling: Before each prompt, `answer()` checks the client's `api_key`, `auth_token` and `credentials` (all three exist on SDK 2.22's client and are `None` with no sign-in). With none set, it prints `Error: Not signed in…` with the README hint and shows `> ` again. `TypeError` is not caught: catching it would hide real bugs. `FakeClient` gets the three attributes and counts as signed in by default. An expired or revoked sign-in still reaches the API and comes back as an `APIError`, which D4 covers. Also kept: the `answer()` helper (keeps `repl()` under the branch cap), no blank line when a reply has no text, and the two extra tests.
- Reason: The check mirrors the SDK's own rule, so it may need updating if the SDK changes how it finds credentials. That is cheaper than a crash on the most common first-run mistake.

**D21** · `run_prompt` says why a prompt ended. Amends D2 and D17

- Date: 2026-12-21. Asked by developer, through the T4 session. Ruled by architect.
- Question: The REPL reads `reply.stop_reason == "tool_use"` as "the turn cap stopped it", which is confusing. Should the loop say why a prompt ended, in PR #4?
- Ruling: Yes, in PR #4. `src/atrax/agent/loop.py` gets `class EndReason(StrEnum)` with `ANSWERED` and `TURN_CAP`, and a frozen dataclass `PromptResult(reply: Message, end: EndReason)`, which `run_prompt` now returns. Until DOR-8, every stop reason other than `tool_use` maps to `ANSWERED`; DOR-8 adds `MAX_TOKENS`, `REFUSAL` and `PAUSE_TURN`. Errors stay exceptions: `anthropic.APIError` still propagates and the REPL catches it (D4). Named `EndReason`, not `StopReason`, because the SDK's `StopReason` already means one reply's stop reason. T4 may change `loop.py` and `test_loop.py` for this, with one extra review round.
- Reason: The caller should not decode SDK stop reasons to learn what the loop did. Keeping failures as exceptions stops a failed prompt from looking like a normal end.
