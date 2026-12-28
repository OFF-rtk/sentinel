"""Each number of a decision or problem names one thing. Several lines of work write these files side by side, so a join could use one twice (issue 74)."""

import re
from collections import Counter

import pytest

from conftest import REPO


@pytest.mark.parametrize("file, letter", [(".claude/decisions.md", "D"), ("docs/journal/problems.md", "P")])
def test_each_number_is_used_once(file, letter):
    headings = re.findall(rf"(?m)^## {letter}-(\d+)(?: to {letter}-(\d+))?", (REPO / file).read_text())
    used = Counter(n for first, last in headings for n in range(int(first), int(last or first) + 1))
    assert len(used) > 50
    assert [f"{letter}-{n:03}" for n, times in used.items() if times > 1] == []
