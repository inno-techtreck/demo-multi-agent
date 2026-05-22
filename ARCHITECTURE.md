# Arhitectura — Demo Multi-Agent

Document de referinta pentru framework-urile, tool-urile si uneltele folosite in acest demo. Complementar fata de [`PLAN_DEMO_MINIMAL.md`](./PLAN_DEMO_MINIMAL.md) (ghid de implementare) si [`CLAUDE.md`](./CLAUDE.md) (context pentru asistent). Diagrama vizuala: [`architecture.drawio`](./architecture.drawio).

---

## 1. Ce demonstreaza demo-ul

Pattern-ul fundamental **multi-agent**: separarea intre **planificare** si **executie**, cu trei agenti care impart **acelasi LLM local**. Punctul didactic cheie — rolul unui agent vine din **system prompt + tools**, nu din modele diferite.

```
Utilizator → Manager (planifica) → Specialist (executa) → Tools → workspace/calcul
```

---

## 2. Stack-ul tehnologic

### 2.1 smolagents (HuggingFace)

Framework-ul de agenti. Foarte mic ca suprafata API, ideal pentru demo. Componentele pe care le folosim:

| Element | Rol |
|---|---|
| `CodeAgent` | Agent care emite **cod Python executabil** la fiecare pas. Deciziile sunt cod. Folosit pentru **Manager**. |
| `ToolCallingAgent` | Agent clasic care emite **JSON tool calls** structurate. Folosit pentru **specialisti** (`math_agent`, `file_agent`). |
| `@tool` decorator | Transforma o functie Python (cu type hints + docstring) intr-o unealta vizibila agentului. Docstring-ul devine descrierea functiei pentru LLM. |
| `managed_agents=[...]` | Mecanism de delegare: un agent "vede" alti agenti ca pe functii apelabile. Pentru `CodeAgent`, sunt expuse ca functii Python; pentru `ToolCallingAgent`, ca tool-uri JSON. |
| `final_answer` tool | Injectat automat in fiecare agent. Marcheaza output-ul final si iese din loop. |

**De ce smolagents (si nu LangChain / AutoGen / CrewAI):**
- Cod minim — intregul demo are ~80 linii in `tools.py` + ~40 in `main.py`.
- Logs color-coded vizibile in terminal — esential pentru demo.
- Distinctia explicita intre `CodeAgent` (cod) si `ToolCallingAgent` (JSON) e perfecta pentru a arata cele doua stiluri side-by-side.

### 2.2 LiteLLM (BerriAI)

Abstractie peste furnizorii de LLM (OpenAI, Anthropic, Bedrock, Ollama, ...). Aici e folosita **exclusiv** ca driver catre Ollama prin `LiteLLMModel`:

```python
model = LiteLLMModel(
    model_id="ollama_chat/qwen2.5:7b",
    api_base="http://localhost:11434",
)
```

**Atentie la prefix:** `ollama_chat/...` vs `ollama/...`:
- `ollama/...` → endpoint `/api/generate` (completion-style). **NU suporta tool calling.**
- `ollama_chat/...` → endpoint `/api/chat`. **Suporta tool calling.**

`ToolCallingAgent` are nevoie de chat endpoint. Daca scapi prefixul gresit, manager-ul (CodeAgent) merge dar specialistii esueaza la primul apel JSON.

### 2.3 Ollama

Server local pentru LLM-uri open. Ruleaza pe `localhost:11434`. **Toata inferenta se face local — zero apeluri catre cloud.**

```bash
ollama serve &                # daca nu ruleaza ca serviciu
ollama pull qwen2.5:7b        # ~4.7 GB, descarcare unica
ollama run qwen2.5:7b "salut" # smoke test independent
```

Troubleshooting clasic: `"Connection refused"` la `localhost:11434` = `ollama serve` nu ruleaza.

### 2.4 qwen2.5:7b

Modelul efectiv. Selectat pentru:
- **Tool calling nativ** (Hermes-style chat template) — esential pentru `ToolCallingAgent`.
- **7B parametri** = trade-off rezonabil intre viteza si capacitatea de planificare multi-step pe hardware obisnuit.
- Fallback: **`qwen2.5:3b`** pentru viteza maxima, in detrimentul acuratetei la coordonare.

### 2.5 uv (Astral)

Manager de pachete + virtualenv. Inlocuieste `pip + venv + pip-tools`. Lockfile-ul `uv.lock` garanteaza instalari reproductibile pe orice masina.

```bash
uv sync                       # instaleaza din uv.lock
uv add <package>              # adauga + actualizeaza lock
uv run python main.py         # ruleaza in venv-ul proiectului
```

Python e pinned la 3.11 prin `.python-version`.

---

## 3. Tools (`tools.py`)

Cele 4 unelte sunt expuse cu `@tool`. **Docstring-ul lor e vizibil LLM-ului** si conduce decizia de apel.

### 3.1 `calculate(expression: str) -> float`

Evaluator aritmetic **bazat pe AST**, NU pe `eval()`.

```python
ast.parse(expression, mode="eval")  # parseaza ca expresie pura
_eval(...)                          # walk in AST, doar noduri whitelisted
```

Operatori acceptati (mapati explicit prin `_OPS`): `+`, `-`, `*`, `/`, `**`, unary `-`. Orice alt nod AST (apel de functie, lookup de variabila, atribut, import, etc.) ridica `ValueError("Operator nepermis")`.

### 3.2 `list_directory(subpath: str = "") -> list[dict]`

Listeaza intrarile dintr-un subdirector al workspace-ului. Intoarce `[{name, type, size_bytes}, ...]`. Strict read-only.

### 3.3 `read_file(name: str, max_chars: int = 5000) -> str`

Citeste continutul unui fisier text (UTF-8). Limita `max_chars` previne ca un fisier mare sa umple contextul LLM-ului (qwen2.5 are context limitat).

### 3.4 `write_file(name: str, content: str) -> str`

Creeaza un fisier text **nou** in workspace. Semantica strict "create", NU "overwrite": daca path-ul exista deja, ridica `FileExistsError`. Creeaza automat directoarele parinte (`subdir/foo.txt` functioneaza fara `mkdir` manual). Returneaza un mesaj de confirmare cu nume + lungimea continutului — feedback util pentru LLM.

```python
@tool
def write_file(name: str, content: str) -> str:
    p = _safe(name)
    if p.exists():
        raise FileExistsError(f"File already exists: {name}")
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding="utf-8")
    return f"created {name} ({len(content)} chars)"
```

Trece prin `_safe()` ca toate tool-urile FS — path traversal blocat (`write_file("../escape.txt", ...)` esueaza inainte de write).

### 3.5 `_safe(subpath: str) -> Path`  *(helper privat)*

Path guard pentru toate tool-urile FS.

```python
WORKSPACE = Path("./demo_data").resolve()

def _safe(subpath: str) -> Path:
    p = (WORKSPACE / subpath).resolve()
    if not p.is_relative_to(WORKSPACE):
        raise ValueError("Path in afara workspace-ului")
    return p
```

`resolve()` urmareste symlinks si normalizeaza `..`. `is_relative_to(WORKSPACE)` verifica ca rezultatul nu iese din sandbox. Asta blocheaza path traversal:

```
read_file("../../etc/passwd")
  → (WORKSPACE / "../../etc/passwd").resolve() == "/etc/passwd"
  → not is_relative_to(WORKSPACE)
  → ValueError
```

**Invariant de pastrat:** orice tool FS nou TREBUIE sa treaca prin `_safe()`. Daca scoti guard-ul, demo-ul devine un exploit local.

---

## 4. Agentii (`main.py`)

### 4.1 Manager — `CodeAgent`

```python
manager = CodeAgent(
    tools=[],
    model=model,
    managed_agents=[math_agent, file_agent],
    max_steps=4,
)
```

| Proprietate | De ce |
|---|---|
| `tools=[]` | **DELIBERAT gol.** Manager-ul are doar rol de planificare + delegare + sinteza. Daca ii dai tools directe, demo-ul de multi-agent se colapseaza — agentul rezolva singur si nu mai deleaga. |
| `managed_agents` | Cei 2 specialisti. `CodeAgent` ii vede ca pe doua functii Python: `math_agent("...")` si `file_agent("...")`. Numele si descrierea lor (vezi §4.2) genereaza signaturi vizibile in promptul manager-ului. |
| `max_steps=4` | Limita de iteratii de planificare. Daca task-ul necesita mai mult, agentul abandoneaza cu un mesaj de eroare. |

**Cum lucreaza:** la fiecare pas, LLM-ul emite un bloc de cod Python (vizibil in logs ca `Code:`). Codul poate apela `math_agent("expr")` / `file_agent("...")` ca pe niste functii. Smolagents executa codul intr-un Python sandbox si trimite output-ul inapoi modelului pentru pasul urmator.

### 4.2 `math_agent` si `file_agent` — `ToolCallingAgent`

```python
math_agent = ToolCallingAgent(
    tools=[calculate],
    model=model,
    name="math_agent",
    description="Math specialist. Evaluates arithmetic expressions ...",
    max_steps=5,
)

file_agent = ToolCallingAgent(
    tools=[list_directory, read_file],
    model=model,
    name="file_agent",
    description="Filesystem specialist. Lists files and reads text ...",
    max_steps=5,
)
```

| Proprietate | De ce |
|---|---|
| `tools=[...]` | **Split exclusiv.** `math_agent` are doar `calculate`; `file_agent` doar tool-urile FS. Manager-ul TREBUIE sa aleaga corect — nu poate "scapa" rutand totul la un singur specialist. |
| `name` + `description` | Astea sunt cum manager-ul "vede" agentul, ca pe o functie cu docstring. Descrierile sunt **in engleza** (modelele open mici coordoneaza mai bine in engleza) si **disjuncte ca domeniu** (orice suprapunere face routing-ul ambiguu). |
| `max_steps=5` | Mai larg decat manager-ul. Workerii pot avea iteratii reasoning + tool call, retry, etc. |

**Cum lucreaza:** LLM-ul emite JSON ca `{"name": "calculate", "arguments": {"expression": "47*83+12"}}`. Smolagents parseaza, executa tool-ul Python, trimite rezultatul inapoi modelului.

---

## 5. De ce DOUA stiluri de agent (CodeAgent vs ToolCallingAgent)

Decizia este didactica. In acelasi demo, vezi **ambele paradigme** smolagents:

| | CodeAgent (manager) | ToolCallingAgent (workers) |
|---|---|---|
| Output | Bloc de cod Python | JSON tool call structurat |
| Flexibilitate | Mare — cod arbitrar in sandbox | Constrans la schema tool-urilor |
| Auditabilitate | Mai grea (cod liber) | Usoara (apel discret) |
| Potrivit pentru | Planificare, control flow, integrare rezultate | Apeluri precise catre unelte concrete |

In logs vei vedea explicit contrastul:

```
[Manager step 1]
  Code:
    content = file_agent("read numbers.txt")
    total = math_agent(f"sum of: {content}")
    final_answer(total)

[file_agent step 1]
  Tool call:
    name: read_file
    arguments: {"name": "numbers.txt"}
```

---

## 6. Workflows demonstrative

Detalii vizuale: [`architecture.drawio`](./architecture.drawio) → pagina **Workflows**.

| # | Prompt | Specialisti implicati | Ce demonstreaza |
|---|---|---|---|
| 1 | "Cat fac 47 * 83 + 12?" | `math_agent` → `calculate` | Routing curat la un singur specialist |
| 2 | "Listeaza fisierele din workspace." | `file_agent` → `list_directory` | Acelasi, alt domeniu |
| 3 | "Calculeaza suma numerelor din numbers.txt." | `file_agent` → `read_file` → manager replan → `math_agent` → `calculate` | **Chaining**: manager-ul integreaza output-ul unui specialist ca input pentru celalalt |

W3 are cea mai mare valoare didactica — singurul scenariu care obliga manager-ul sa coordoneze efectiv intre cei doi specialisti.

---

## 7. Conventii (invariante de pastrat)

1. **Manager fara tools.** `tools=[]` la `CodeAgent`. Altfel demo-ul de delegare se colapseaza.
2. **Tool-uri FS prin `_safe()`.** Fara exceptii. Orice tool FS nou trece prin guard.
3. **`ollama_chat/` nu `ollama/`** in `model_id`. Tool calling cere chat endpoint.
4. **Prompts de sistem in engleza.** Agent `name` + `description` in engleza. Textul user-facing (REPL, logs) poate ramane in romana.
5. **Split exclusiv al tool-urilor intre specialisti.** Fara suprapunere, ca sa fie vizibila decizia de routing.

---

## 8. Structura fisierelor

```
demo-multi-agent/
├── main.py                  # cei 3 agenti + REPL
├── tools.py                 # cele 3 unelte + _safe()
├── demo_data/               # workspace (sandbox FS)
│   ├── lorem.txt
│   ├── notes.md
│   └── numbers.txt          # 1..200, cate un numar pe linie
├── pyproject.toml           # smolagents + litellm
├── uv.lock                  # lock reproductibil
├── .python-version          # 3.11
├── architecture.drawio      # diagrama vizuala (2 pagini)
├── ARCHITECTURE.md          # acest document
├── CLAUDE.md                # context pentru Claude Code
├── PLAN_DEMO_MINIMAL.md     # ghid de implementare (sursa adevarata pentru arhitectura)
└── README.md
```
