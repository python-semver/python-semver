"""Regression tests added by the 10x betterment loop.

Each pass that changes a hot path adds tests here proving the public
contract (values, errors, error types) is unchanged.
"""

import pytest

from semver import Version


# --- Pass 1: __init__ fast path -------------------------------------------
@pytest.mark.parametrize(
    "parts",
    [{"major": -1}, {"major": 1, "minor": -1}, {"major": 1, "patch": -1}],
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


def test_slow_path_negative_after_conversion():
    with pytest.raises(ValueError, match="is negative"):
        Version(-(10**20))  # too large for the fast path, still negative
    with pytest.raises(ValueError, match="is negative"):
        Version("-1")


# --- Pass 2: parse() positional construction -------------------------------
def test_parse_optional_minor_patch_unchanged():
    assert Version.parse("1", optional_minor_and_patch=True).to_tuple() == (
        1,
        0,
        0,
        None,
        None,
    )
    assert Version.parse("1.2-rc.1+b", True).to_tuple() == (1, 2, 0, "rc.1", "b")


def test_parse_huge_numeric_part_unchanged():
    big = "9" * 100
    assert Version.parse(f"{big}.0.0").major == int(big)
    with pytest.raises(ValueError, match="not valid SemVer"):
        Version.parse("01.2.3")


# --- Pass 3: slot-direct compare + lazy prerelease keys --------------------
def test_spec_precedence_chain():
    # The ordering example from https://semver.org/#spec-item-11
    chain = [
        "1.0.0-alpha",
        "1.0.0-alpha.1",
        "1.0.0-alpha.beta",
        "1.0.0-beta",
        "1.0.0-beta.2",
        "1.0.0-beta.11",
        "1.0.0-rc.1",
        "1.0.0",
    ]
    versions = [Version.parse(text) for text in chain]
    assert [str(v) for v in sorted(reversed(versions))] == chain


def test_prerelease_key_normalization_unchanged():
    assert Version(1, 0, 0, "007").compare(Version(1, 0, 0, "7")) == 0
    assert Version(1, 0, 0, "2") < Version(1, 0, 0, "10")
    # Unicode decimal digits keep numeric treatment, as before.
    assert Version(1, 0, 0, "\u0662") < Version(1, 0, 0, "10")
    assert Version(1, 0, 0, "a") > Version(1, 0, 0, "999")


# --- Pass 4: _comparator caching -------------------------------------------
def test_comparator_notimplemented_and_warning_unchanged():
    v = Version.parse("1.0.0")
    assert v.__eq__(123) is NotImplemented
    assert v.__lt__(None) is NotImplemented
    assert (v == 123) is False
    with pytest.warns(DeprecationWarning):
        assert (v == "1.0.0") is True
    with pytest.warns(DeprecationWarning):
        assert (v != "2.0.0") is True
    # Repeated mixed-type comparisons exercise the cached-types path.
    assert v < (2, 0, 0)
    assert v == {"major": 1, "minor": 0, "patch": 0}
