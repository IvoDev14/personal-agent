# Personal Agent

[![CI](https://github.com/IvoDev14/personal-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/IvoDev14/personal-agent/actions/workflows/ci.yml)

A command-line AI agent built from scratch in Python. It implements the **ReAct** (Reasoning + Acting) loop on top of Google's **Gemma 3** and gets its tools from **Model Context Protocol (MCP)** servers, without using an agent framework.

## Features

- **Hand-written ReAct loop**: the model plans, calls a tool, observes the result and repeats, for up to 10 steps per query.
- **Tool calling through prompting**: tool schemas are injected into the system prompt and the model answers in a strict JSON format.
- **Pluggable tools**: each folder in `modules/` with an `mcp.json` file is loaded as an MCP server at startup.
- **Error recovery**: malformed JSON and tool failures are sent back to the model so it can correct itself.

## How it works

```mermaid
flowchart TD
    U([User query]) --> L[Gemma 3]
    L --> P{Valid JSON?}
    P -- No --> E[Send error back] --> L
    P -- Tool call --> M[MCP server runs the tool]
    M -- Observation or error --> L
    P -- Final text --> A([Answer])
```

An illustrative exchange:

```text
User >> How many Python files are in core?
🔄 Agent requires action: search_files with args: {'path': 'core', 'pattern': '**/*.py'}
   -> Observation: ...

Agent says: There are 4 Python files in core.
```

## Getting started

Requirements: **Python 3.11+**, **Node.js** (the filesystem server runs through `npx`) and a [Gemini API key](https://aistudio.google.com/apikey).

```bash
git clone https://github.com/IvoDev14/personal-agent.git
cd personal-agent
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # then add your API key
python main.py
```

Type `exit` to quit. Run it from the repository root, since `modules/` is resolved from the working directory. Use `LOG_LEVEL=DEBUG python main.py` to see the raw model responses.

> [!WARNING]
> The filesystem server can read **and write** everything in the project folder, including `.env`, and whatever it reads is sent to the model. To restrict it, change the path in `modules/filesystem/mcp.json`.

## Adding tools

Create `modules/<name>/mcp.json` with the command that starts any stdio MCP server:

```json
{
  "command": "npx",
  "args": ["-y", "@modelcontextprotocol/server-filesystem", "./"]
}
```

The project ships with this one, the official [filesystem server](https://github.com/modelcontextprotocol/servers/tree/main/src/filesystem).

## Project structure

```text
main.py                  Interactive CLI
config/prompts.py        System prompt and output schema
config/settings.py       Model, temperature and step limit
core/orchestrator.py     Module loading and ReAct loop
core/mcp_client.py       MCP server connections and tool dispatch
core/client.py           Google GenAI client
modules/                 MCP server definitions
tests/                   Unit tests and a minimal MCP server fixture
```

## Design notes

- **No agent framework**: the goal is to understand and control each step of the loop.
- **JSON protocol in the prompt**: tool use depends only on the model following a text format, not on a provider's native function-calling API.
- **MCP instead of built-in tools**: adding a capability takes a config file, with no changes to the agent's code.
- **Persistent connections**: MCP servers start once and are reused across queries.

## Development

```bash
pip install ruff
ruff check . && ruff format --check .
python -m unittest discover -s tests -t .
```

## License

[MIT](LICENSE)
