# Atrax

Our own Python agent harness on the Claude API, named after the funnel-web spider. Built to learn
how AI agents work: the loop that calls the model, runs its tools and feeds the results back.

- Linear project: https://linear.app/dorantula/project/python-ai-harness-8bfb84ebad46
- Design doc: https://linear.app/dorantula/document/how-a-python-ai-harness-works-bf7fcd6b3577

| Epic | What it builds |
|---|---|
| DOR-2 | Toy harness: the core loop, a system prompt and four tools |
| DOR-3 | Working CLI: streaming, edit and search tools, caching, test tasks |
| DOR-4 | Useful personal tool: sandboxed shell, permissions, compaction, sessions |
| DOR-5 | Extensions: subagents, MCP client, web fetch, memory |

Plan an epic from this folder with `/chamely:epic DOR-<n>`.
