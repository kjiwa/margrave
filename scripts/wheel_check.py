"""Imports the modules of the installed wheel, alone or beside camosur."""

import importlib
import importlib.metadata
import importlib.resources
import pkgutil
import sys

ADAPTER = "margrave.camosur"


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


def in_adapter(name: str) -> bool:
    return name == ADAPTER or name.startswith(f"{ADAPTER}.")


def check_names() -> None:
    names = top_level_names()
    if names != {"margrave"}:
        sys.exit(
            f"the wheel installs top-level packages {sorted(names)}, not only margrave"
        )


def check_typed() -> None:
    if not importlib.resources.files("margrave").joinpath("py.typed").is_file():
        sys.exit("the wheel has no margrave/py.typed")


def core() -> None:
    check_names()
    check_typed()
    for name in module_names():
        if not in_adapter(name):
            importlib.import_module(name)
    if "camosur" in sys.modules:
        sys.exit("a core module imported camosur")


def camosur(config: str) -> None:
    from camosur.brain import activities
    from camosur.runner.config import Options, Probes, load

    check_names()
    load(config, Options(probes=Probes(env={"OPENAI_API_KEY": "unused"})))
    for name in module_names():
        importlib.import_module(name)
    from margrave.camosur.activity import WEST_MARCHES

    if WEST_MARCHES not in activities.load_activities():
        sys.exit("camosur does not load the west_marches activity")
    if "west_marches" not in activities.route_shapes():
        sys.exit("camosur does not know the west_marches route")
    if "west_marches" not in activities.eval_routes():
        sys.exit("camosur does not know the west_marches eval route")


if __name__ == "__main__":
    if sys.argv[1] == "core":
        core()
    else:
        camosur(sys.argv[2])
