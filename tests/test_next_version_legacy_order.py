"""Legacy prerelease counters must not make next_version move backwards."""

import pytest

from semver import Version


@pytest.mark.parametrize(
    "current,token,expected",
    [
        ("1.2.3-rc9", "rc", "1.2.4-rc10"),
        ("1.2.3-rc99", "rc", "1.2.4-rc100"),
        ("1.2.3-rc999+build.7", "rc", "1.2.4-rc1000"),
        ("1.2.3-beta9", "beta", "1.2.4-beta10"),
        ("1.2.3-alpha.beta9", "alpha.beta", "1.2.4-alpha.beta10"),
        ("1.2.3-0rc9", "0rc", "1.2.4-0rc10"),
        ("0.0.0-rc9", "rc", "0.0.1-rc10"),
        ("1.2.3-rc8", "rc", "1.2.3-rc9"),
        ("1.2.3-rc98", "rc", "1.2.3-rc99"),
        ("1.2.3-rc099", "rc", "1.2.3-rc100"),
        ("1.2.3-rc09", "rc", "1.2.3-rc10"),
        ("1.2.3-rc.9", "rc", "1.2.3-rc.10"),
    ],
)
def test_next_legacy_counter_preserves_order(current, token, expected):
    original = Version.parse(current)
    result = original.next_version("prerelease", token)
    assert str(result) == expected
    assert result > original
    assert result.build is None
    assert Version.parse(str(result)).to_tuple() == result.to_tuple()
    assert str(original) == current


def test_repeated_legacy_bumps_preserve_order_and_subclass():
    class Release(Version):
        pass

    current = Release.parse("1.2.3-rc8+build.7")
    for expected in ("1.2.3-rc9", "1.2.4-rc10", "1.2.4-rc11"):
        result = current.next_version("prerelease")
        assert isinstance(result, Release)
        assert str(result) == expected
        assert result > current
        assert result.build is None
        current = result


@pytest.mark.parametrize(
    "current,token,expected",
    [
        # Digit-ending tokens must not split numeric or alphanumeric identifiers
        ("1.2.3-rc.10", "rc.1", "1.2.4-rc.1.1"),
        ("1.2.3-rc.19", "rc.1", "1.2.4-rc.1.1"),
        ("1.2.3-rc.100+build.7", "rc.1", "1.2.4-rc.1.1"),
        ("1.2.3-10", "1", "1.2.4-1.1"),
        ("1.2.3-19", "1", "1.2.4-1.1"),
        ("1.2.3-100", "1", "1.2.4-1.1"),
        ("1.2.3-rc19", "rc1", "1.2.4-rc1.1"),
        ("1.2.3-rc100", "rc1", "1.2.4-rc1.1"),
        # Same-family, forward-switch, and hyphen-ending legacy controls
        ("1.2.3-rc.0+build.5", "rc.1", "1.2.3-rc.1.1"),
        ("1.2.3-rc.1.2", "rc.1", "1.2.3-rc.1.3"),
        ("1.2.3-rc.1", "rc.1", "1.2.3-rc.2"),
        ("1.2.3-rc1", "rc1", "1.2.3-rc1.0"),
        ("1.2.3-rc1.2", "rc1", "1.2.3-rc1.3"),
        ("1.2.3-rc-1", "rc-", "1.2.3-rc-2"),
        ("1.2.3-rc-9", "rc-", "1.2.4-rc-10"),
    ],
)
def test_next_version_does_not_split_identifiers_for_digit_ending_tokens(
    current, token, expected
):
    original = Version.parse(current)
    result = original.next_version("prerelease", token)
    assert str(result) == expected
    assert result > original
    assert result.build is None
    assert Version.parse(str(result)).to_tuple() == result.to_tuple()
    assert str(original) == current


def test_next_version_ignores_non_ascii_and_leading_zero_legacy_matches():
    leading_zero = Version(1, 2, 3, prerelease="01")
    result = leading_zero.next_version("prerelease", "0")
    assert str(result) == "1.2.4-0.1"
    assert result > leading_zero
    assert Version.parse(str(result)).to_tuple() == result.to_tuple()

    non_ascii = Version(1, 2, 3, prerelease="rc\u0669")
    result = non_ascii.next_version("prerelease", "rc")
    assert str(result) == "1.2.4-rc.1"
    assert result > non_ascii
    assert Version.parse(str(result)).to_tuple() == result.to_tuple()


def test_next_version_digit_ending_token_preserves_subclass():
    class Release(Version):
        pass

    original = Release.parse("1.2.3-rc.19+build.7")
    result = original.next_version("prerelease", "rc.1")
    assert isinstance(result, Release)
    assert str(result) == "1.2.4-rc.1.1"
    assert result > original
    assert result.build is None
