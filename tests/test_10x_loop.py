"""Regression tests added by the 10x betterment loop.

Each pass that changes a hot path adds tests here proving the public
contract (values, errors, error types) is unchanged.
"""

import pytest

from semver import Version


# --- Pass 1: __init__ fast path -------------------------------------------
@pytest.mark.parametrize(
    "parts",
    [dict(major=-1), dict(major=1, minor=-1), dict(major=1, patch=-1)],
)
def test_fast_path_negative_still_raises(parts):
    with pytest.raises(ValueError, match="is negative"):
        Version(**parts)


def test_fast_path_common_values():
    v = Version(10, 20, 30, "rc.1", "build.5")
    assert v.to_tuple() == (10, 20, 30, "rc.1", "build.5")


def test_slow_path_large_int_still_validated():
    assert Version(10**20).major == 10**20
    with pytest.raises(ValueError, match="maximum length"):
        Version(10**300)


def test_slow_path_bool_and_str_inputs_unchanged():
    assert Version(True).major == 1  # bool goes through int() as before
    assert Version("3", "2", "1").to_tuple()[:3] == (3, 2, 1)
