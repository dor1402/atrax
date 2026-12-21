# Decisions: the `agent` layer

For `src/atrax/agent/`: the loop, its settings and the system prompt.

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
