"""Imports the modules of the installed wheel."""

import importlib
import importlib.metadata
import importlib.resources
import pkgutil
import sys


def top_level_names() -> set[str]:
    return {
        name
        for name, owners in importlib.metadata.packages_distributions().items()
        if "margrave" in owners
    }


def module_names():
    yield "margrave"
    for found in pkgutil.walk_packages(
        importlib.import_module("margrave").__path__, "margrave."
    ):
        yield found.name


def check_names() -> None:
    names = top_level_names()
    if names != {"margrave"}:
        sys.exit(
            f"the wheel installs top-level packages {sorted(names)}, not only margrave"
        )


def check_typed() -> None:
    if not importlib.resources.files("margrave").joinpath("py.typed").is_file():
        sys.exit("the wheel has no margrave/py.typed")


def main() -> None:
    check_names()
    check_typed()
    for name in module_names():
        importlib.import_module(name)


if __name__ == "__main__":
    main()
