"""The public names: what each curated module promises, resolvable and documented."""

import ast
import importlib
import inspect
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
CURATED = (
    "actions",
    "campaigns",
    "characters",
    "expedition",
    "memory",
    "repository",
    "srd",
    "table",
    "text",
)
MODULES = ("margrave", *(f"margrave.{name}" for name in CURATED))


def _names(module_name: str) -> list[str]:
    return getattr(importlib.import_module(module_name), "__all__", [])


def _definitions(obj) -> dict[str, ast.AST]:
    tree = ast.parse(Path(inspect.getfile(obj)).read_text())
    return {
        node.name: node
        for node in tree.body
        if isinstance(node, ast.FunctionDef | ast.ClassDef)
    }


def _documented(obj) -> bool:
    """Read from the source: dataclasses and named tuples generate a `__doc__`."""
    return bool(ast.get_docstring(_definitions(obj)[obj.__name__]))


@pytest.mark.parametrize("module_name", MODULES)
def test_the_module_has_a_docstring_and_an_all(module_name):
    module = importlib.import_module(module_name)
    assert module.__doc__
    assert _names(module_name)


@pytest.mark.parametrize("module_name", MODULES)
def test_every_public_name_resolves(module_name):
    module = importlib.import_module(module_name)
    assert [n for n in _names(module_name) if not hasattr(module, n)] == []


@pytest.mark.parametrize("module_name", MODULES)
def test_every_public_function_and_class_has_a_docstring(module_name):
    module = importlib.import_module(module_name)
    objects = [getattr(module, n) for n in _names(module_name)]
    undocumented = [
        obj.__name__
        for obj in objects
        if (inspect.isfunction(obj) or inspect.isclass(obj)) and not _documented(obj)
    ]
    assert undocumented == []


def test_every_repository_method_has_a_docstring():
    from margrave.repository import Repository

    methods = {
        name: value
        for name, value in vars(Repository).items()
        if inspect.isfunction(value) and not name.startswith("_")
    }
    assert methods
    assert [name for name, value in methods.items() if not value.__doc__] == []


def test_the_root_reexports_every_curated_module():
    assert set(CURATED) <= set(_names("margrave"))


def test_importing_the_root_does_not_import_the_adapter():
    code = "import sys, margrave; print('margrave.camosur' in sys.modules)"
    out = subprocess.run(
        [sys.executable, "-c", code],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    assert out.stdout.strip() == "False"


def test_the_readme_example_imports_only_from_the_root():
    block = re.search(
        r"```python\n(.*?)```", (ROOT / "README.md").read_text(), re.DOTALL
    )
    assert block is not None
    imported = {
        node.module
        for node in ast.walk(ast.parse(block.group(1)))
        if isinstance(node, ast.ImportFrom)
        and node.module
        and node.module.split(".")[0] == "margrave"
    }
    assert imported == {"margrave"}
