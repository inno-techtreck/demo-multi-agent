# Demo Agent AI Local — Doi agenti, un LLM

> Demo minimal de arhitectura multi-agent ruland complet local. Fara RAG, fara memorie persistenta. Scopul: sa arate vizibil bucla de delegare **Manager → Worker → Tools** intr-un proiect demoable in ~45 min.

## 1. Obiectiv

Doi agenti colaboreaza pentru a rezolva o cerere a utilizatorului:
- **Manager Agent** — planifica, deleaga, sintetizeaza raspunsul final. Nu are unelte proprii.
- **Worker Agent** — primeste sub-task-uri concrete de la Manager si executa apelurile catre unelte.

Ambii ruleaza pe acelasi LLM local prin Ollama. Diferenta vine din **rolul si capabilitatile** atribuite (system prompt + tools), nu din modele diferite.

## 2. Stack

| Component | Tehnologie |
|---|---|
| LLM | **Ollama** + `qwen2.5:7b` (sau `qwen2.5:3b` pentru viteza) |
| Framework agenti | **smolagents** |
| Limbaj | Python 3.11+ |
| Manager pachete | `uv` |

## 3. Arhitectura

```
        Utilizator
           │ prompt
           ▼
   ┌───────────────┐
   │  MANAGER      │  CodeAgent, fara unelte directe
   │  (planifica)  │  ───┐
   └───────────────┘     │ deleaga task
                         ▼
                 ┌───────────────┐
                 │  WORKER       │  ToolCallingAgent
                 │  (executa)    │  ───┐
                 └───────────────┘     │ apeleaza
                                       ▼
                          ┌────────────────────────┐
                          │ calculate              │
                          │ list_directory         │
                          │ read_file              │
                          └────────────────────────┘
```

Manager-ul „vede" Worker-ul ca pe o functie de nivel inalt pe care o poate apela. Worker-ul „vede" cele 3 tools clasice.

## 4. Structura proiect

```
demo-multi-agent/
├── main.py          # cei doi agenti + REPL
├── tools.py         # cele 3 unelte
├── pyproject.toml
└── demo_data/       # fisiere de test
    ├── lorem.txt
    ├── notes.md
    └── numbers.txt
```

## 5. Implementare

### Pasul 1 — Setup (~10 min)

```bash
# 1. Ollama + model
brew install ollama                  # macOS (Linux: curl install script)
ollama serve &                       # daca nu ruleaza ca serviciu
ollama pull qwen2.5:7b               # ~4.7 GB

# 2. Proiect Python
uv init demo-multi-agent && cd demo-multi-agent
uv add smolagents litellm

# 3. Date de demo
mkdir demo_data
echo "Lorem ipsum dolor sit amet, consectetur adipiscing elit." > demo_data/lorem.txt
printf "# Notes\n\nProiect demo multi-agent.\nFolosim smolagents.\n" > demo_data/notes.md
seq 1 200 > demo_data/numbers.txt
```

**Verificare:** `ollama run qwen2.5:7b "salut"` raspunde.

### Pasul 2 — Cele 3 unelte (`tools.py`, ~10 min)

```python
import ast, operator
from pathlib import Path
from smolagents import tool

WORKSPACE = Path("./demo_data").resolve()

# --- calculator ---
_OPS = {
    ast.Add: operator.add, ast.Sub: operator.sub,
    ast.Mult: operator.mul, ast.Div: operator.truediv,
    ast.Pow: operator.pow, ast.USub: operator.neg,
}

def _eval(node):
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, ast.BinOp):
        return _OPS[type(node.op)](_eval(node.left), _eval(node.right))
    if isinstance(node, ast.UnaryOp):
        return _OPS[type(node.op)](_eval(node.operand))
    raise ValueError("Operator nepermis")

@tool
def calculate(expression: str) -> float:
    """Evalueaza o expresie matematica simpla.

    Args:
        expression: Expresie aritmetica, ex. "12 * 5 + 3" sau "(10-2)**2".
    """
    return _eval(ast.parse(expression, mode="eval").body)

# --- filesystem (constrans la WORKSPACE) ---
def _safe(subpath: str) -> Path:
    p = (WORKSPACE / subpath).resolve()
    if not p.is_relative_to(WORKSPACE):
        raise ValueError("Path in afara workspace-ului")
    return p

@tool
def list_directory(subpath: str = "") -> list[dict]:
    """Listeaza fisierele dintr-un subdirector al workspace-ului.

    Args:
        subpath: Subdirector relativ (gol = radacina workspace).
    """
    p = _safe(subpath)
    return [
        {"name": f.name, "type": "dir" if f.is_dir() else "file", "size_bytes": f.stat().st_size}
        for f in p.iterdir()
    ]

@tool
def read_file(name: str, max_chars: int = 5000) -> str:
    """Citeste continutul unui fisier text din workspace.

    Args:
        name: Numele fisierului (relativ la workspace).
        max_chars: Numar maxim de caractere intoarse (default 5000).
    """
    return _safe(name).read_text(encoding="utf-8")[:max_chars]
```

### Pasul 3 — Cei doi agenti (`main.py`, ~15 min)

```python
from smolagents import CodeAgent, ToolCallingAgent, LiteLLMModel
from tools import calculate, list_directory, read_file

# Un singur LLM local pentru ambii agenti
model = LiteLLMModel(
    model_id="ollama_chat/qwen2.5:7b",
    api_base="http://localhost:11434",
)

# AGENT 2: Worker — executa actiuni concrete prin tools
worker = ToolCallingAgent(
    tools=[calculate, list_directory, read_file],
    model=model,
    name="worker",
    description=(
        "Specialist care executa actiuni concrete pe sistem: "
        "calcule matematice, listare directoare, citire fisiere text. "
        "Da-i instructiuni clare si concise; va alege singur uneltele "
        "potrivite si va intoarce rezultatul."
    ),
    max_steps=5,
)

# AGENT 1: Manager — planifica si deleaga catre Worker
manager = CodeAgent(
    tools=[],                    # fara unelte directe
    model=model,
    managed_agents=[worker],     # vede worker-ul ca pe o functie
    max_steps=4,
)

if __name__ == "__main__":
    print("Demo agent — scrie o cerere (sau 'exit' pentru iesire)")
    while True:
        try:
            task = input("\n> ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if task.lower() in {"exit", "quit"}:
            break
        if not task:
            continue
        result = manager.run(task)
        print(f"\n=== RASPUNS FINAL ===\n{result}")
```

### Pasul 4 — Demo (~5 min)

```bash
uv run python main.py
```

Cereri demo, in ordinea cresterii complexitatii:

1. **„Listeaza fisierele din workspace."**
   → Manager deleaga la Worker → `list_directory` → raspuns.
   *Un singur tool call, demonstreaza calea minima Manager → Worker → Tool.*

2. **„Care e cel mai mare fisier si cate caractere are continutul lui?"**
   → Manager planifica: 1) afla cel mai mare, 2) citeste-l, 3) numara caracterele.
   → Worker face `list_directory`, apoi `read_file` pe fisierul ales.
   *Multi-step, arata avantajul separarii planificare/executie.*

3. **„Calculeaza suma numerelor din `numbers.txt`."**
   → Manager → Worker citeste fisierul → foloseste `calculate` (sau insumeaza intern, depinde de model).
   *Arata combinarea a doua unelte intr-un singur task.*

## 6. Ce trebuie observat in demo (pentru explicatii)

In logs-urile smolagents (color-coded), vei vedea distinct:

1. **Manager-ul** primeste task-ul si genereaza cod Python care apeleaza `worker("sub-task...")` ca pe o functie.
2. **Worker-ul** primeste sub-task-ul si decide ce unealta sa apeleze (JSON tool call vizibil).
3. **Tool-urile** intorc rezultate concrete (afisate in logs).
4. **Worker-ul** intoarce un raspuns sumar catre Manager.
5. **Manager-ul** poate decide sa mai delege sau sa sintetizeze raspunsul final.

**Punctul didactic cheie:** acesta e patternul fundamental de multi-agent — **separare intre planificare si executie**. Manager-ul gandeste „ce trebuie facut", Worker-ul gandeste „cum se face".

## 7. Variatii rapide pentru explorare (optional)

| Schimbare | Ce demonstreaza |
|---|---|
| Inlocuieste `ToolCallingAgent` cu `CodeAgent` la worker | Diferenta intre tool calls JSON vs. cod Python executabil |
| Adauga un al 3-lea agent (de ex. doar matematica) | Cum manager-ul alege intre specialisti |
| Schimba modelul in `qwen2.5:3b` | Trade-off viteza vs. acuratete coordonare |
| Reduce `max_steps` la 1 pe manager | Cum esueaza task-urile complexe daca planul e prea scurt |

## 8. Troubleshooting

- **„Connection refused"** → `ollama serve` nu ruleaza.
- **Manager-ul nu apeleaza worker-ul** → verifica ca modelul suporta tool calling (Qwen 2.5 da; modele mai vechi sau cele non-instruct nu).
- **Raspunsuri lente** → schimba pe `qwen2.5:3b` sau `phi4-mini`.
- **Output haotic in romana** → toate prompturile system din smolagents sunt in engleza; modelele open-source mici se descurca mai bine cu cereri in engleza. Daca insisti pe romana, foloseste 7B+.

---

**Timp total estimat:** ~45 min de la zero la primul demo functional.
**Cod total scris de tine:** ~80 linii in `tools.py` + ~30 linii in `main.py`.
