"""The library stands alone: no host is named, and the prose uses the library's own words."""

import ast
import io
import re
import subprocess
import tokenize
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
HOST = "camo" + "sur"
HOST_EXEMPT = {"CHANGELOG.md"}
PROSE_FILES = ("README.md", "CONTRIBUTING.md", "SECURITY.md")
NOT_USED = (
    HOST,
    "IRC",
    "channel",
    "nick",
    "model",
    "prompt",
    "persona",
    "budget",
    "tool",
    "operator",
    "!dnd",
)
CASE_SENSITIVE = ("META",)


def _word(term: str, flags: int = 0) -> re.Pattern[str]:
    return re.compile(rf"(?<!\w){re.escape(term)}(?!\w)", flags)


PATTERNS = [_word(t, re.IGNORECASE) for t in NOT_USED] + [
    _word(t) for t in CASE_SENSITIVE
]


def _tracked() -> list[Path]:
    out = subprocess.run(
        ["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, check=True
    ).stdout
    return [ROOT / p for p in out.decode().split("\0") if p and (ROOT / p).is_file()]


def _text(path: Path) -> str | None:
    try:
        return path.read_text()
    except UnicodeDecodeError:
        return None


def _hits(text: str) -> list[str]:
    return [p.pattern for p in PATTERNS if p.search(text)]


def _library_python() -> list[Path]:
    return [
        p
        for p in (ROOT / "margrave").rglob("*.py")
        if "tests" not in p.relative_to(ROOT).parts
    ]


def _docstrings(tree: ast.AST) -> list[tuple[int, str]]:
    found = []
    for node in ast.walk(tree):
        if isinstance(
            node, ast.Module | ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef
        ):
            body = node.body
            if (
                body
                and isinstance(body[0], ast.Expr)
                and isinstance(body[0].value, ast.Constant)
                and isinstance(body[0].value.value, str)
            ):
                found.append((body[0].lineno, body[0].value.value))
    return found


def _comments(source: str) -> list[tuple[int, str]]:
    return [
        (t.start[0], t.string)
        for t in tokenize.generate_tokens(io.StringIO(source).readline)
        if t.type == tokenize.COMMENT
    ]


@pytest.mark.skipif(not (ROOT / ".git").exists(), reason="needs the git checkout")
def test_no_tracked_file_names_the_host():
    pattern = re.compile(HOST, re.IGNORECASE)
    offenders = [
        str(p.relative_to(ROOT))
        for p in _tracked()
        if p.relative_to(ROOT).as_posix() not in HOST_EXEMPT
        and p != Path(__file__).resolve()
        and (text := _text(p)) is not None
        and pattern.search(text)
    ]
    assert offenders == []


@pytest.mark.parametrize(
    "path", _library_python(), ids=lambda p: p.relative_to(ROOT).as_posix()
)
def test_library_docstrings_and_comments_use_the_librarys_words(path):
    source = path.read_text()
    prose = _docstrings(ast.parse(source)) + _comments(source)
    offenders = [(line, _hits(text)) for line, text in prose if _hits(text)]
    assert offenders == []


@pytest.mark.parametrize("name", PROSE_FILES)
def test_the_documents_use_the_librarys_words(name):
    offenders = [
        (number, _hits(line))
        for number, line in enumerate((ROOT / name).read_text().splitlines(), 1)
        if _hits(line)
    ]
    assert offenders == []
