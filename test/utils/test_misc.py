#! python3
# -*- encoding: utf-8 -*-
"""Tests for miscellaneous utility helpers.

@File   :   test_misc.py
@Created:   2026/12/29
@Author :   SwordJack
@Contact:   https://github.com/SwordJack/
"""

import pytest

from isobase.utils import is_none_or_empty, none_if_empty


@pytest.mark.parametrize(
    "value",
    [
        None,
        "",
        b"",
        bytearray(),
        memoryview(b""),
        [],
        (),
        {},
        set(),
        frozenset(),
        range(0),
    ],
)
def test_is_none_or_empty_true(value):
    """Empty values and None are detected as empty."""
    assert is_none_or_empty(value) is True


@pytest.mark.parametrize(
    "value",
    [
        0,
        0.0,
        False,
        True,
        "a",
        b"a",
        [1],
        (1,),
        {"a": 1},
        {1},
        range(1),
        object(),
    ],
)
def test_is_none_or_empty_false(value):
    """Non-empty values and legitimate falsy values are not empty."""
    assert is_none_or_empty(value) is False


def test_none_if_empty():
    """none_if_empty normalizes only None or empty values to None."""
    assert none_if_empty("") is None
    assert none_if_empty([]) is None
    assert none_if_empty(0) == 0
    assert none_if_empty(False) is False
    assert none_if_empty("x") == "x"
    assert none_if_empty({"a": 1}) == {"a": 1}
