"""The core imports the standard library and itself, nothing of the camosur adapter."""

import ast
import sys
from pathlib import Path

CORE_DIR = Path(__file__).resolve().parents[1]
OWN = "margrave"
CORE = (
    "campaigns",
    "characters",
    "dice",
    "encounters",
    "expedition",
    "hexmap",
    "intent",
    "journal",
    "loot",
    "memory",
    "repository",
    "roster",
    "rounds",
    "rules",
    "sites",
    "srd",
    "table",
    "text",
    "actions",
    "town",
)


def _modules(tree: ast.AST) -> list[tuple[int, str]]:
    found: list[tuple[int, str]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found += [(node.lineno, a.name) for a in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module:
            found.append((node.lineno, node.module))
            if node.module == OWN:
                found += [(node.lineno, f"{OWN}.{a.name}") for a in node.names]
    return found


def _allowed(module: str) -> bool:
    if module.split(".")[0] in sys.stdlib_module_names:
        return True
    return module == OWN or any(module == f"{OWN}.{name}" for name in CORE)


def test_every_core_module_exists():
    assert [n for n in CORE if not (CORE_DIR / f"{n}.py").exists()] == []


def test_every_module_beside_the_adapter_is_a_core_module():
    modules = {p.stem for p in CORE_DIR.glob("*.py") if p.stem != "__init__"}
    assert sorted(modules - set(CORE)) == []


def test_the_core_imports_only_the_standard_library_and_itself():
    offenders = [
        f"{name}.py:{line} {module}"
        for name in CORE
        if (CORE_DIR / f"{name}.py").exists()
        for line, module in _modules(ast.parse((CORE_DIR / f"{name}.py").read_text()))
        if not _allowed(module)
    ]
    assert offenders == []


def test_the_core_does_not_log():
    offenders = [
        f"{name}.py:{line}"
        for name in CORE
        if (CORE_DIR / f"{name}.py").exists()
        for line, module in _modules(ast.parse((CORE_DIR / f"{name}.py").read_text()))
        if module.split(".")[0] == "logging"
    ]
    assert offenders == []
