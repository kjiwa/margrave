"""The public names: what each curated module promises, resolvable and documented."""

import ast
import importlib
import inspect
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
PACKAGE_DIR = ROOT / "margrave"


def _names(module_name: str) -> list[str]:
    return getattr(importlib.import_module(module_name), "__all__", [])


CURATED = tuple(
    name
    for name in _names("margrave")
    if inspect.ismodule(getattr(importlib.import_module("margrave"), name))
)
MODULES = ("margrave", *(f"margrave.{name}" for name in CURATED))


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


def _defines_all(path: Path) -> bool:
    return any(
        isinstance(node, ast.Assign)
        and any(isinstance(t, ast.Name) and t.id == "__all__" for t in node.targets)
        for node in ast.parse(path.read_text()).body
    )


def test_the_root_lists_exactly_the_modules_that_define_an_all():
    defining = {
        p.stem
        for p in PACKAGE_DIR.glob("*.py")
        if p.stem != "__init__" and _defines_all(p)
    }
    assert set(CURATED) == defining


def test_the_root_lists_only_modules_and_the_names_a_host_passes_around():
    others = set(_names("margrave")) - set(CURATED)
    assert others == {"MemoryRepository", "Repository", "TextPolicy"}


def _undocumented_members(cls) -> list[str]:
    """The public methods and fields of a class whose source has no docstring."""
    body = _definitions(cls)[cls.__name__].body
    missing = []
    for node, following in zip(body, [*body[1:], None], strict=True):
        if isinstance(node, ast.FunctionDef) and not node.name.startswith("_"):
            if not inspect.getdoc(getattr(cls, node.name)):
                missing.append(f"{cls.__name__}.{node.name}")
        elif (
            isinstance(node, ast.AnnAssign)
            and isinstance(node.target, ast.Name)
            and not node.target.id.startswith("_")
        ):
            note = following.value if isinstance(following, ast.Expr) else None
            if not (isinstance(note, ast.Constant) and isinstance(note.value, str)):
                missing.append(f"{cls.__name__}.{node.target.id}")
    return missing


@pytest.mark.parametrize("module_name", MODULES)
def test_every_public_method_and_field_has_a_docstring(module_name):
    module = importlib.import_module(module_name)
    classes = [
        obj
        for obj in (getattr(module, n) for n in _names(module_name))
        if inspect.isclass(obj) and obj.__module__ == module_name
    ]
    assert [m for cls in classes for m in _undocumented_members(cls)] == []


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
