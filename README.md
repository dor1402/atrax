# Atrax

Our own Python agent harness on the Claude API, named after the funnel-web spider. Built to learn
how AI agents work: the loop that calls the model, runs its tools and feeds the results back.

- Linear project: https://linear.app/dorantula/project/atrax-8bfb84ebad46
- Design doc: https://linear.app/dorantula/document/how-a-python-ai-harness-works-bf7fcd6b3577

| Milestone | What it builds |
|---|---|
| Toy harness | The core loop, a system prompt and four tools |
| Working CLI | Streaming, edit and search tools, caching, test tasks |
| Useful personal tool | Sandboxed shell, permissions, compaction, sessions |
| Extensions | Subagents, MCP client, web fetch, memory |

Each milestone holds a few epics in Linear. Plan an epic from this folder with `/chamely:epic DOR-<n>`.

## Run

Sign in with `ant auth login`, or set `ANTHROPIC_API_KEY`. Then start the REPL:

```bash
uv run atrax
```

Type a prompt at `> `. After each turn it prints the tokens that turn used. Type `/exit` or press
Ctrl-D to leave. Atrax runs on macOS and Linux only.

Atrax can read and write files in the folder it runs in, without asking. It asks before every
shell command: type `y` to run it, or press Enter to decline.

## Develop

Needs [uv](https://docs.astral.sh/uv/). These four commands are the checks CI runs:

```bash
uv sync --locked
uv run ruff check
uv run ruff format --check
uv run pytest
```

CI also fails when any `.py` file under `src/` is longer than 500 lines.

The folder layout and the rules for changing the code are in [CLAUDE.md](CLAUDE.md).
