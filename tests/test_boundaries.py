"""The core modules must not see the simulator's hidden truth, or do any I/O."""

import ast
from pathlib import Path

import pytest

import lemon

PACKAGE = Path(lemon.__file__).parent
CORE = ["model", "baseline", "detector", "placement", "quarantine", "threshold", "controller"]

# An allowlist, so a new import has to be considered rather than slip through.
ALLOWED = {
    "__future__",
    "bisect",
    "collections",
    "dataclasses",
    "enum",
    "heapq",
    "itertools",
    "math",
    "numpy",
    "statistics",
    "typing",
    *(f"lemon.{name}" for name in CORE),
}
IO_CALLS = {"open", "print", "input", "__import__", "exec", "eval"}


def violations(source: str) -> list[str]:
    found: list[str] = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            names = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            # Core modules sit directly in the package, so "." means "lemon".
            module = ".".join(filter(None, ["lemon" if node.level else "", node.module]))
            names = [f"lemon.{a.name}" for a in node.names] if module == "lemon" else [module]
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            if node.func.id in IO_CALLS:
                found.append(f"{node.func.id}()")
            continue
        else:
            continue
        for name in names:
            root = name.split(".")[0]
            if (name if root == "lemon" else root) not in ALLOWED:
                found.append(name)
    return found


@pytest.mark.parametrize("name", CORE)
def test_core_module_is_isolated(name: str) -> None:
    path = PACKAGE / f"{name}.py"
    if not path.exists():
        pytest.skip(f"{name}.py is not written yet")
    assert violations(path.read_text()) == []


@pytest.mark.parametrize(
    "source",
    [
        "import lemon.sim.faults",
        "import lemon",
        "from lemon import sim",
        "from lemon.eval import metrics",
        "from . import sim",
        "from .sim.faults import Fault",
        "import os",
        "print('hello')",
    ],
)
def test_checker_catches(source: str) -> None:
    assert violations(source)


@pytest.mark.parametrize(
    "source", ["import math", "from lemon.model import Job", "from .model import Job"]
)
def test_checker_allows(source: str) -> None:
    assert violations(source) == []
