"""Regression coverage for negative numbers truncated to zero by int()."""

import unittest
from decimal import Decimal
from fractions import Fraction
from numbers import Number

from semver import Version


class NegativeFractionalPartsTests(unittest.TestCase):
    def test_reject_negative_fractional_parts(self):
        for part in ("major", "minor", "patch"):
            for value in (-0.5, Decimal("-0.5"), Fraction(-1, 2)):
                with self.subTest(part=part, value=value):
                    with self.assertRaisesRegex(ValueError, f"'{part}' is negative"):
                        Version(**{"major": 1, part: value})

    def test_preserve_nonnegative_integer_conversion(self):
        for part in ("major", "minor", "patch"):
            for value in (
                0,
                -0.0,
                Decimal("-0"),
                0.5,
                1.9,
                Decimal("0.5"),
                Fraction(1, 2),
                "0",
                b"0",
            ):
                with self.subTest(part=part, value=value):
                    version = Version(**{"major": 1, part: value})
                    self.assertEqual(getattr(version, part), int(value))

    def test_preserve_custom_integer_conversion(self):
        class IntegerLike:
            def __int__(self):
                return 2

        for part in ("major", "minor", "patch"):
            with self.subTest(part=part):
                version = Version(**{"major": 1, part: IntegerLike()})
                self.assertEqual(getattr(version, part), 2)

    def test_preserve_unordered_numeric_zero(self):
        class Zero(Number):
            def __int__(self):
                return 0

        self.assertEqual(Version(Zero()), Version(0))

    def test_reject_converted_negative_integers(self):
        class NegativeIntegerLike:
            def __int__(self):
                return -1

        for value in (-1, "-1", NegativeIntegerLike()):
            with self.subTest(value=value):
                with self.assertRaisesRegex(ValueError, "'major' is negative"):
                    Version(value)

    def test_replace_rejects_negative_fractional_parts(self):
        original = Version(1, 2, 3)
        for part in ("major", "minor", "patch"):
            with self.subTest(part=part):
                with self.assertRaisesRegex(ValueError, f"'{part}' is negative"):
                    original.replace(**{part: -0.5})
                self.assertEqual(original.to_tuple(), (1, 2, 3, None, None))

    def test_preserve_nonfinite_conversion_errors(self):
        for value in (float("inf"), float("-inf"), Decimal("Infinity")):
            with self.subTest(value=value):
                with self.assertRaises(OverflowError):
                    Version(value)
        for value in (float("nan"), Decimal("NaN")):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    Version(value)
