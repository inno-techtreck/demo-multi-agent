# demo-multi-agent

Demo de arhitectura multi-agent ruland **complet local** — fara API keys cloud. Trei agenti [smolagents](https://github.com/huggingface/smolagents) impart acelasi LLM Qwen 2.5 servit local prin [Ollama](https://ollama.com/).

## Ce demonstreaza

Pattern-ul fundamental **Manager → Specialist → Tools**:

- **Manager** (`CodeAgent`, fara tools proprii) planifica si deleaga.
- **`math_agent`** (`ToolCallingAgent`) — specialist matematic.
- **`file_agent`** (`ToolCallingAgent`) — specialist filesystem (read/write sandboxed).
- 4 tools: `calculate`, `list_directory`, `read_file`, `write_file`. Cele FS sunt limitate la `./demo_data/` printr-un path guard.

**Punctul didactic:** toti agentii ruleaza pe acelasi LLM. Rolul vine din *system prompt + tools*, nu din modele diferite.

## Quick start

```bash
# Prerequisites
brew install ollama uv          # macOS (sau curl install pentru Linux)
ollama serve &
ollama pull qwen2.5:7b          # ~4.7 GB

# Setup + run
uv sync
uv run python main.py
```

Exemple de cereri la REPL:
- `Cat fac 47 * 83 + 12?` — routing curat la `math_agent`
- `Listeaza fisierele din workspace.` — routing curat la `file_agent`
- `Calculeaza suma numerelor din numbers.txt.` — chaining intre cei doi specialisti
- `Creeaza un fisier 'salut.txt' cu textul 'hello world'.` — side-effect persistent

## Documentatie

- [`ARCHITECTURE.md`](./ARCHITECTURE.md) — framework-uri, tools, decizii de design (referinta)
- [`PLAN_DEMO_MINIMAL.md`](./PLAN_DEMO_MINIMAL.md) — ghid de implementare pas-cu-pas
- [`architecture.drawio`](./architecture.drawio) — diagrama vizuala (2 pagini: Architecture + Workflows). Deschide cu [app.diagrams.net](https://app.diagrams.net), drawio desktop, sau extensia VS Code.

## Stack

| Layer | Tehnologie |
|---|---|
| Agenti | [smolagents](https://github.com/huggingface/smolagents) (HuggingFace) |
| Model driver | [LiteLLM](https://github.com/BerriAI/litellm) (prefix `ollama_chat/` pentru tool calling) |
| LLM | [Ollama](https://ollama.com/) + `qwen2.5:7b` (fallback: `qwen2.5:3b` pentru viteza) |
| Package manager | [uv](https://github.com/astral-sh/uv) (Python 3.11) |

## Troubleshooting

- **`Connection refused` la `localhost:11434`** → `ollama serve` nu ruleaza.
- **Manager-ul nu apeleaza specialistii** → modelul nu suporta tool calling (Qwen 2.5 da; modele mai vechi nu).
- **Raspunsuri lente** → schimba pe `qwen2.5:3b`.
- **Routing ambiguu intre specialisti** → ascute descrierile lor in [`main.py`](./main.py).

## Status

Demo educational. Cod minimal (~120 linii totale). Vezi [`PLAN_DEMO_MINIMAL.md`](./PLAN_DEMO_MINIMAL.md) §7 pentru variatii sugerate (model diferit, agenti aditionali, etc.).
