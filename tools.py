import ast
import operator
from pathlib import Path

from smolagents import tool

WORKSPACE = Path("./demo_data").resolve()

_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Pow: operator.pow,
    ast.USub: operator.neg,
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


@tool
def write_file(name: str, content: str) -> str:
    """Creates a new text file in the workspace. Fails if the file already exists.

    Args:
        name: filename relative to the workspace (subdirs allowed, will be created).
        content: text content to write (UTF-8).
    """
    p = _safe(name)
    if p.exists():
        raise FileExistsError(f"File already exists: {name}")
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding="utf-8")
    return f"created {name} ({len(content)} chars)"
