# Design decisions

The few choices in Atrax that are hard to reverse, or that would surprise someone new to the
code, with the reason for each. Rules that `CLAUDE.md`, ruff or CI already enforce are not
repeated here. Add an entry only for a decision of the same weight, and change an entry when
its decision changes.

## The loop gets its settings from outside

Since 2026-12-21.

- **Decision:** the model, `max_tokens` and the turn cap live in a frozen `Settings`
  (`src/atrax/agent/settings.py`). `run_prompt` requires it, with no default. `cli` builds it.
- **Why:** the loop must not own its configuration. Flags, environment variables and config
  files are read in `cli` and passed in. A default would let a caller skip that without
  anyone noticing.

## A prompt ends with a reason, or with an exception

Since 2026-12-21.

- **Decision:** `run_prompt` returns `PromptResult(reply, end)`. `end` is an `EndReason`:
  `ANSWERED` or `TURN_CAP`, with one more value for each stop reason the loop learns to
  handle. A failure, such as an API error, is raised, never returned as a reason.
- **Why:** callers should not decode the SDK's `stop_reason` to learn what the loop did. A
  failure returned as a reason would look like a normal end. The name is `EndReason` because
  the SDK's `StopReason` already means why one reply stopped.

## The REPL survives API errors and a missing sign-in

Since 2026-12-21.

- **Decision:** an `anthropic.APIError` during a prompt prints one `Error:` line and returns
  to `> ` with the same `messages`. Before each prompt, the REPL checks that the client has an
  API key, an auth token or saved credentials, and prints a sign-in hint if it has none.
- **Why:** after an error, `messages` ends with a user message, and the API accepts the next
  user message after it, so nothing has to be removed (`messages` is append-only). With no
  sign-in at all, the SDK raises a plain `TypeError`, not an `APIError`. Catching `TypeError`
  would hide real bugs, so the REPL checks the same three fields the SDK reads. If the SDK
  changes how it finds credentials, update this check.
