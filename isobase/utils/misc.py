#! python3
# -*- encoding: utf-8 -*-
"""Miscellaneous helpers for value checks and normalization.

@File   :   misc.py
@Created:   2026/12/29
@Author :   SwordJack
@Contact:   https://github.com/SwordJack/
"""

from collections.abc import Sized
from typing import Any


def is_none_or_empty(value: Any) -> bool:
    """Checks whether a value is ``None`` or an empty sized object.

    ``0``, ``0.0``, and ``False`` are legitimate values and are not
    considered empty.

    Args:
        value (Any): The value to check.

    Returns:
        bool: True if ``value`` is ``None`` or has zero length (for example
            empty strings, bytes, lists, tuples, dicts, sets, etc.).
    """
    if value is None:
        return True
    if isinstance(value, Sized):
        return len(value) == 0
    return False


def none_if_empty(value: Any) -> Any:
    """Returns ``None`` for ``None`` or empty values, otherwise ``value``.

    Args:
        value (Any): The value to normalize.

    Returns:
        Any: ``None`` if :func:`is_none_or_empty` is True, else ``value``.
    """
    if is_none_or_empty(value):
        return None
    return value
