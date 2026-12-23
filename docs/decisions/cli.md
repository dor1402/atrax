# Decisions: the `cli` layer

For `src/atrax/cli/`: the `atrax` command and the REPL.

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

## The approval prompt shows everything before it asks

Since 2026-12-22.

- **Decision:** before a shell command runs, the REPL shows the whole command, with
  unprintable characters escaped, and asks. It drops input typed before the question, and
  only `y` or `yes` runs the command. Every tool call of a reply prints before any of them
  runs.
- **Why:** until the sandbox (DOR-12), this prompt is the only guard on shell commands, and
  the model writes them, so they are untrusted. A terminal code can hide the real command. A
  key pressed early could approve a command nobody has read. `write_file` does not ask, so
  the user must see a file being rewritten before approving a command that runs it.
