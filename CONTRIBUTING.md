# Contributing

## Setup and checks

```sh
python3.13 -m venv .venv
. .venv/bin/activate
pip install -r requirements-dev.txt
pip install -e .
pytest
mypy margrave
pre-commit install
pre-commit run --all-files
```

`pre-commit install` also installs a pre-push hook that scans the tree and history for private strings. Set `PRIVACY_DENYLIST_FILE` to a file with one fixed string per line (blank and `#` lines are ignored); the hook blocks a push when it is unset, when the file lists no string, or on a match. It needs pre-commit 4.4.0 or later.

## API reference

CI builds the reference from the public docstrings, and a pull request that breaks the build fails:

```sh
pip install -r requirements-docs.txt
PYTHON=python sh scripts/docs.sh build/docs
```

## Rules a change keeps

- The library imports the standard library and itself; a test enforces it.
- Every public name, method and field has a docstring, and every module in `margrave.__all__` defines its own `__all__`; a test enforces both.
- The strings a game master reads, such as an action's description and its result and refusal lines, are part of the interface. Change one only on purpose, and say so in the changelog.
- Shell scripts are POSIX `sh` (`shellcheck -s sh`).
- A bug fix includes a test for the defect class, not only the reported instance.

## Scope

margrave is a single-maintainer project. Bug reports and focused fixes are welcome. Before opening a PR for a new feature or dependency, open an issue to align on scope.
