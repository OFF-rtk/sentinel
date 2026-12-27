"""Fails on purpose, to see the checks turn red (issue 5). The next commit removes it."""


def test_red_on_purpose():
    assert 1 == 2
