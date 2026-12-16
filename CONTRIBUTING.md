# Contributing

## Setup and checks

```sh
python3.13 -m venv .venv
. .venv/bin/activate
pip install -r requirements-dev.txt
pip install -e '.[camosur]' 'camosur[all]'
pytest
pre-commit install
pre-commit run --all-files
```

`pytest margrave/tests` runs the core alone; install nothing from the second `pip install` line to see it pass without camosur.

CI also type-checks the package and builds the API reference from the public docstrings:

```sh
mypy margrave
pip install -r requirements-docs.txt
PYTHON=python sh scripts/docs.sh build/docs
```

`pre-commit install` also installs a pre-push hook that scans the tree and history for private strings. Set `PRIVACY_DENYLIST_FILE` to a file with one fixed string per line (blank and `#` lines are ignored); the hook blocks a push when it is unset, when the file lists no string, or on a match. It needs pre-commit 4.4.0 or later.

The campaign page's script has its own checks, with the Node version in `web/.nvmrc`; the browser check reads camosur's theme script from the installed package:

```sh
cd web
npm ci
npm run lint
npx playwright install chromium firefox
npm test
```

The core imports the standard library and itself, and the adapter reaches camosur only through public names; tests enforce both. Shell scripts are POSIX `sh` (`shellcheck -s sh`). A bug fix should include a test for the defect class, not only the reported instance.

## Versions

margrave's `camosur` extra names the camosur minor version the adapter is written against. Within a camosur minor version no name the adapter imports changes; a camosur release that changes one raises the minor version, and margrave follows in a release of its own.

## Evals

`python -m camosur.brain.evals --route west_marches --models <model-id> --cases-dir margrave/camosur/evals/cases` runs the game's cases against a model. A change to a prompt needs about 15 runs of the whole suite.

## Scope

margrave is a single-maintainer project. Bug reports and focused fixes are welcome. Before opening a PR for a new feature or dependency, open an issue to align on scope.
