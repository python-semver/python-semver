"""Regression coverage for negative numbers truncated to zero by int()."""

from decimal import Decimal
from fractions import Fraction
from numbers import Number

import pytest

from semver import Version


class IntegerLike(Number):
    def __init__(self, value):
        self.value = value

    def __int__(self):
        return int(self.value)


class OrderedNumber(IntegerLike):
    def __lt__(self, other):
        return self.value < other


@pytest.mark.parametrize("part", ["major", "minor", "patch"])
@pytest.mark.parametrize(
    "value", [-0.5, Decimal("-0.5"), Fraction(-1, 2), OrderedNumber(-0.5)]
)
def test_reject_negative_fractional_parts(part, value):
    with pytest.raises(ValueError, match=f"'{part}' is negative"):
        Version(**{"major": 1, part: value})


@pytest.mark.parametrize("part", ["major", "minor", "patch"])
@pytest.mark.parametrize(
    "value",
    [
        0,
        False,
        True,
        -0.0,
        Decimal("-0"),
        0.5,
        1.9,
        Decimal("0.5"),
        Fraction(1, 2),
        "0",
        b"0",
        IntegerLike(0),
        IntegerLike(2),
        OrderedNumber(0.5),
    ],
)
def test_preserve_nonnegative_integer_conversion(part, value):
    version = Version(**{"major": 1, part: value})
    assert getattr(version, part) == int(value)


@pytest.mark.parametrize("value", [-1, "-1", IntegerLike(-1)])
def test_reject_converted_negative_integers(value):
    with pytest.raises(ValueError, match="'major' is negative"):
        Version(value)


def test_check_original_sign_even_if_custom_int_returns_positive():
    class Magnitude(int):
        def __int__(self):
            return abs(self)

    with pytest.raises(ValueError, match="'major' is negative"):
        Version(Magnitude(-1))


@pytest.mark.parametrize("part", ["major", "minor", "patch"])
def test_replace_rejects_negative_fractional_parts(part):
    original = Version(1, 2, 3)
    with pytest.raises(ValueError, match=f"'{part}' is negative"):
        original.replace(**{part: -0.5})
    assert original.to_tuple() == (1, 2, 3, None, None)


@pytest.mark.parametrize(
    ("value", "error"),
    [
        (float("inf"), OverflowError),
        (float("-inf"), OverflowError),
        (Decimal("Infinity"), OverflowError),
        (Decimal("-Infinity"), OverflowError),
        (float("nan"), ValueError),
        (Decimal("NaN"), ValueError),
        (Decimal("sNaN"), ValueError),
    ],
)
def test_preserve_nonfinite_conversion_errors(value, error):
    with pytest.raises(error):
        Version(value)
