# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project status

Early scaffold. Only `main.py` (a hello-world stub) exists in code; the intended architecture is fully specified in `PLAN_DEMO_MINIMAL.md` (written in Romanian). When implementing, follow that plan as the source of truth — do not invent a different architecture.

## Commands

Package management uses `uv` (the lockfile is `uv.lock`, Python pinned to 3.11 via `.python-version`).

```bash
uv sync                       # install dependencies from uv.lock
uv add <package>              # add a new dependency
uv run python main.py         # run the entry point
```

There is no test suite, linter, or build step configured yet.

## Runtime prerequisite: local Ollama

The demo is designed to run entirely **locally** against an Ollama server — no cloud API keys. Before running `main.py`:

```bash
ollama serve &                # if not running as a service
ollama pull qwen2.5:7b        # default model; qwen2.5:3b is the speed fallback
```

`api_base` is `http://localhost:11434`. "Connection refused" almost always means `ollama serve` is not running.

## Architecture (per PLAN_DEMO_MINIMAL.md)

The goal is to demonstrate the **Manager → Worker → Tools** delegation loop using `smolagents`, with **both agents sharing the same local LLM**. The educational point is that role separation comes from *system prompt + tools*, not from different models.

- **Manager** — `CodeAgent` with `tools=[]` and `managed_agents=[worker]`. Plans, delegates, synthesizes the final answer. It calls the worker as if it were a Python function (the `CodeAgent` style: model emits executable Python).
- **Worker** — `ToolCallingAgent` with the three tools below. Receives concrete sub-tasks from the manager and emits JSON tool calls.
- **Tools** (in `tools.py`): `calculate` (AST-based safe arithmetic eval), `list_directory`, `read_file`. The filesystem tools are constrained to the `./demo_data/` workspace via a `_safe()` path-resolution check — preserve this sandboxing if you extend the tools.

The choice of `CodeAgent` for the manager and `ToolCallingAgent` for the worker is deliberate: it visibly contrasts the two smolagents execution styles in the logs during the demo.

## Conventions to preserve

- Keep the manager toolless. Its job is planning/delegation; giving it direct tools collapses the demo's whole point.
- Keep filesystem tools sandboxed to `WORKSPACE` (resolve + `is_relative_to` check). Any new fs tool must go through the same `_safe()` helper.
- The `LiteLLMModel` `model_id` uses the `ollama_chat/...` prefix — not `ollama/...` — because tool calling requires the chat endpoint.
- Project docs and the plan are in Romanian; smolagents' built-in system prompts are English. The plan notes that small open models coordinate better in English, so prefer English for system-level prompts even when user-facing text is Romanian.
