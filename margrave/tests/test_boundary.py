"""Every module imports only the standard library and the package itself, and none logs."""

import ast
import sys
from pathlib import Path

PACKAGE_DIR = Path(__file__).resolve().parents[1]
OWN = "margrave"
MODULES = sorted(p.stem for p in PACKAGE_DIR.glob("*.py") if p.stem != "__init__")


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


def _imports(name: str) -> list[tuple[int, str]]:
    return _modules(ast.parse((PACKAGE_DIR / f"{name}.py").read_text()))


def _allowed(module: str) -> bool:
    if module.split(".")[0] in sys.stdlib_module_names:
        return True
    return module == OWN or any(module == f"{OWN}.{name}" for name in MODULES)


def test_modules_import_only_the_standard_library_and_the_package():
    offenders = [
        f"{name}.py:{line} {module}"
        for name in MODULES
        for line, module in _imports(name)
        if not _allowed(module)
    ]
    assert offenders == []


def test_modules_do_not_log():
    offenders = [
        f"{name}.py:{line}"
        for name in MODULES
        for line, module in _imports(name)
        if module.split(".")[0] == "logging"
    ]
    assert offenders == []
