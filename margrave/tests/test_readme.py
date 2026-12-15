"""The README's library example runs as written."""

import re
from pathlib import Path

README = Path(__file__).resolve().parents[2] / "README.md"


def test_the_library_example_runs_and_prints_the_check(capsys):
    block = re.search(r"```python\n(.*?)```", README.read_text(), re.DOTALL)
    assert block is not None

    exec(compile(block.group(1), "README.md", "exec"), {})

    assert capsys.readouterr().out.startswith("ada Stealth: d20 ")
