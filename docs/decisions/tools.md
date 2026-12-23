# Decisions: the `tools` layer

For `src/atrax/tools/`: the tool contract and the tools.

## Tool input is a pydantic model

Since 2026-12-21.

- **Decision:** each `Tool` declares its input as a `ToolInput`, a pydantic model that refuses
  unknown fields. `tool_param` sends the model's JSON schema to the API, and `run_tools` checks
  the model's input against it before `run` is called. `run` gets the checked model, not a raw
  dict.
- **Why:** nobody hand-writes JSON Schema, and every tool gets typed, checked input. pydantic
  already comes with `anthropic`, so the direct dependency installs nothing new.

## A tool never crashes the loop

Since 2026-12-21.

- **Decision:** `run_tools` turns every failure into an `is_error` tool result: input that
  fails the check, a `ToolError` the tool raises on purpose, and any other `Exception`. Only
  `BaseException`s such as `KeyboardInterrupt` get through.
- **Why:** the model reads the error and tries another way. A crash would end the prompt.
  This is the one place in the code where a broad `except Exception` is meant to be. Tools
  raise `ToolError` with a message written for the model.

## File tools stay inside the project folder

Since 2026-12-21.

- **Decision:** every file tool resolves its path against the working folder that `cli` passes
  in, follows symlinks, and refuses any path that ends up outside that folder, with an
  `is_error` result. `write_file` also refuses anything inside a `.git` folder.
- **Why:** the model writes the paths, so they are untrusted. Without the check, `read_file`
  and `write_file` could reach any file the user can, with no approval step. `run_bash` is not
  limited this way: it asks the user before every command instead. Files in `.git` can make a
  later, harmless-looking git command run hidden code.
