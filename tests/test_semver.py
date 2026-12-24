from typing import Any
import pytest  # noqa

from semver import Version

UTF8_VERSION = "1.0.0"


@pytest.mark.parametrize("part", Version.NAMES)
@pytest.mark.parametrize("kind", ["str", "bytes", "int", "negative-int"])
def test_constructor_rejects_oversized_parts(part, kind):
    if kind == "str":
        value = "1" * (Version.MAX_LENGTH + 1)
    elif kind == "bytes":
        value = b"1" * (Version.MAX_LENGTH + 1)
    else:
        value = 10 ** 10_000
        if kind == "negative-int":
            value = -value
    parts = {"major": 1, part: value}
    with pytest.raises(ValueError, match="maximum length"):
        Version(**parts)


@pytest.mark.parametrize("part", ["major", "minor", "patch"])
def test_constructor_rejects_oversized_custom_integer(part):
    class OversizedInteger:
        def __int__(self) -> int:
            return 10 ** 10_000

    parts: dict[str, Any] = {"major": 1, part: OversizedInteger()}
    with pytest.raises(ValueError, match="maximum length"):
        Version(**parts)


@pytest.mark.parametrize("part", Version.NAMES)
def test_constructor_version_length_boundary(part):
    overhead = 4 if part in ("major", "minor", "patch") else 6
    value = "1" * (Version.MAX_LENGTH - overhead)
    parts = {"major": 1, part: value}
    assert len(str(Version(**parts))) == Version.MAX_LENGTH
    parts[part] = value + "1"
    with pytest.raises(ValueError, match="maximum length"):
        Version(**parts)


def test_constructor_counts_combined_parts_and_separators():
    version = Version(1, prerelease="a", build="b" * (Version.MAX_LENGTH - 8))
    assert len(str(version)) == Version.MAX_LENGTH
    with pytest.raises(ValueError, match="maximum length"):
        version.replace(prerelease="aa")


@pytest.mark.parametrize("part", ["major", "minor", "patch", "prerelease", "build"])
def test_bump_rejects_version_exceeding_length_limit(part):
    overhead = 4 if part in ("major", "minor", "patch") else 6
    value = "9" * (Version.MAX_LENGTH - overhead)
    parts: dict[str, Any] = {"major": 1, part: value}
    version = Version(**parts)
    with pytest.raises(ValueError, match="maximum length"):
        getattr(version, "bump_" + part)()
    assert len(str(version)) == Version.MAX_LENGTH


@pytest.mark.parametrize(
    "string,expected", [("rc", "rc"), ("rc.1", "rc.2"), ("2x", "3x")]
)
def test_should_private_increment_string(string, expected):
    assert Version._increment_string(string) == expected


@pytest.mark.parametrize(
    "ver",
    [
        {"major": -1},
        {"major": 1, "minor": -2},
        {"major": 1, "minor": 2, "patch": -3},
        {"major": 1, "minor": -2, "patch": 3},
    ],
)
def test_should_not_allow_negative_numbers(ver):
    with pytest.raises(ValueError, match=".* is negative. .*"):
        Version(**ver)


@pytest.mark.parametrize("part", ["major", "minor", "patch"])
@pytest.mark.parametrize(
    "value",
    [
        "1_0",
        " 1",
        "1 ",
        "1\n",
        "٢",
        "1٢",
        b"1_0",
        b" 1",
        bytearray(b"1_0"),
        bytearray(b" 1"),
        memoryview(b"1_0"),
        memoryview(b" 1"),
        memoryview(b"1\n"),
    ],
)
def test_should_reject_strings_that_are_not_plain_integers(part, value):
    with pytest.raises(ValueError, match=f"'{part}' is not a valid number"):
        Version(**{"major": 1, part: value})


@pytest.mark.parametrize(
    "value",
    [
        "7",
        "07",
        "+7",
        b"7",
        bytearray(b"7"),
        bytearray(b"+7"),
        memoryview(b"7"),
        memoryview(b"+7"),
    ],
)
def test_should_keep_accepting_plain_integer_strings(value):
    assert Version(value, value, value) == Version(7, 7, 7)


@pytest.mark.parametrize("part", ["major", "minor", "patch"])
def test_should_reject_oversized_bytearray_by_length(part):
    # Leading zeros keep the number small, so only the length check can raise.
    value = bytearray(b"0" * (Version.MAX_LENGTH + 1))
    with pytest.raises(ValueError, match="maximum length"):
        Version(**{"major": 1, part: value})


@pytest.mark.parametrize("part", ["major", "minor", "patch"])
def test_should_reject_oversized_memoryview_by_length(part):
    # Leading zeros keep the number small, so only the length check can raise.
    value = memoryview(b"0" * (Version.MAX_LENGTH + 1))
    with pytest.raises(ValueError, match="maximum length"):
        Version(**{"major": 1, part: value})


def test_should_versioninfo_to_dict(version):
    resultdict = version.to_dict()
    assert isinstance(resultdict, dict), "Got type from to_dict"
    assert list(resultdict.keys()) == ["major", "minor", "patch", "prerelease", "build"]


def test_should_versioninfo_to_tuple(version):
    result = version.to_tuple()
    assert isinstance(result, tuple), "Got type from to_dict"
    assert len(result) == 5, "Different length from to_tuple()"


def test_version_info_should_be_iterable(version):
    assert tuple(version) == (
        version.major,
        version.minor,
        version.patch,
        version.prerelease,
        version.build,
    )


def test_should_be_able_to_use_strings_as_major_minor_patch():
    v = Version("1", "2", "3")
    assert isinstance(v.major, int)
    assert isinstance(v.minor, int)
    assert isinstance(v.patch, int)
    assert v.prerelease is None
    assert v.build is None
    assert Version("1", "2", "3") == Version(1, 2, 3)


def test_using_non_numeric_string_as_major_minor_patch_throws():
    with pytest.raises(ValueError):
        Version("a")
    with pytest.raises(ValueError):
        Version(1, "a")
    with pytest.raises(ValueError):
        Version(1, 2, "a")


def test_should_be_able_to_use_integers_as_prerelease_build():
    v = Version(1, 2, 3, 4, 5)
    assert isinstance(v.prerelease, str)
    assert isinstance(v.build, str)
    assert Version(1, 2, 3, 4, 5) == Version(1, 2, 3, "4", "5")


def test_should_be_able_to_use_bytes_as_prerelease_build():
    v = Version(1, 2, 3, b"rc.1", b"build.4")
    assert v.prerelease == "rc.1"
    assert v.build == "build.4"
    assert str(v) == "1.2.3-rc.1+build.4"


def test_should_be_able_to_use_bytearray_as_prerelease_build():
    v = Version(1, 2, 3, bytearray(b"rc.1"), bytearray(b"build.4"))
    assert v.prerelease == "rc.1"
    assert v.build == "build.4"
    assert str(v) == "1.2.3-rc.1+build.4"
    assert Version.parse(str(v)) == v


def test_should_be_able_to_use_memoryview_as_prerelease_build():
    v = Version(1, 2, 3, memoryview(b"rc.1"), memoryview(b"build.4"))
    assert v.prerelease == "rc.1"
    assert v.build == "build.4"
    assert str(v) == "1.2.3-rc.1+build.4"
    assert Version.parse(str(v)) == v


def test_should_replace_prerelease_build_with_bytearray():
    v = Version(1, 2, 3).replace(
        prerelease=bytearray(b"rc.2"), build=bytearray(b"build.5")
    )
    assert str(v) == "1.2.3-rc.2+build.5"


def test_should_versioninfo_isvalid():
    assert Version.is_valid("1.0.0") is True
    assert Version.is_valid("foo") is False


@pytest.mark.parametrize(
    "version,expected",
    [
        pytest.param(b"1.0.0", True, id="valid-bytes"),
        pytest.param(b"foo", False, id="invalid-version-bytes"),
        pytest.param(UTF8_VERSION.encode("UTF-8"), True, id="utf8-encoded-version"),
        pytest.param(b"\xff", False, id="invalid-utf8"),
    ],
)
def test_is_valid_bytes(version, expected):
    assert Version.is_valid(version) is expected


def test_versioninfo_compare_should_raise_when_passed_invalid_value():
    with pytest.raises(TypeError):
        Version(1, 2, 3).compare(4)


@pytest.mark.parametrize(
    "old, new",
    [
        ((1, 2, 3), (1, 2, 3)),
        ((1, 2, 3), (1, 2, 4)),
        ((1, 2, 4), (1, 2, 3)),
        ((1, 2, 3, "rc.0"), (1, 2, 4, "rc.0")),
        ((0, 1, 0), (0, 1, 0)),
    ],
)
def test_should_succeed_compatible_match(old, new):
    old = Version(*old)
    new = Version(*new)
    assert old.is_compatible(new)


@pytest.mark.parametrize(
    "old, new",
    [
        ((1, 1, 0), (1, 0, 0)),
        ((2, 0, 0), (1, 5, 0)),
        ((1, 2, 3, "rc.1"), (1, 2, 3, "rc.0")),
        ((1, 2, 3, "rc.1"), (1, 2, 4, "rc.0")),
        ((0, 1, 0), (0, 1, 1)),
        ((1, 0, 0), (1, 0, 0, "rc1")),
        ((1, 0, 0, "rc1"), (1, 0, 0)),
    ],
)
def test_should_fail_compatible_match(old, new):
    old = Version(*old)
    new = Version(*new)
    assert not old.is_compatible(new)


@pytest.mark.parametrize(
    "wrongtype",
    [
        "wrongtype",
        dict(a=2),
        list(),
    ],
)
def test_should_fail_with_incompatible_type_for_compatible_match(wrongtype):
    with pytest.raises(TypeError, match="Expected a Version type .*"):
        v = Version(1, 2, 3)
        v.is_compatible(wrongtype)


def test_should_succeed_with_compatible_subclass_for_is_compatible():
    class CustomVersion(Version): ...

    assert CustomVersion(1, 0, 0).is_compatible(Version(1, 0, 0))


@pytest.mark.parametrize(
    "old, new",
    [
        # build metadata is ignored for compatibility, also for major 0
        ((0, 1, 2, None, "build.1"), (0, 1, 2, None, "build.2")),
        ((1, 2, 3, None, "build.1"), (1, 2, 3, None, "build.2")),
    ],
)
def test_should_ignore_build_metadata_in_is_compatible(old, new):
    assert Version(*old).is_compatible(Version(*new))


@pytest.mark.parametrize(
    "old,new",
    [
        (Version(0, 1, 2), Version(0, 1, 2, prerelease="")),
        (Version(1, 2, 3, prerelease=""), Version(1, 2, 3)),
        (Version(0, 1, 2, prerelease="rc.07"), Version(0, 1, 2, prerelease="rc.7")),
    ],
)
def test_equal_versions_are_compatible_with_equivalent_prereleases(old, new):
    assert old == new
    assert old.is_compatible(new)
    assert new.is_compatible(old)


def test_is_compatible_uses_prerelease_precedence_for_minor_updates():
    old = Version(1, 2, 3, prerelease="rc.07")
    assert old.is_compatible(Version(1, 3, 0, prerelease="rc.7"))
    assert not old.is_compatible(Version(1, 3, 0, prerelease="rc.8"))

@pytest.mark.parametrize("part", ["prerelease", "build"])
@pytest.mark.parametrize(
    "value",
    [
        "alpha..1",
        ".alpha",
        "alpha.",
        "alpha_beta",
        "alpha beta",
        "rc/build",
        "rc+build",
        b"alpha..1",
        bytearray(b"alpha..1"),
    ],
)
def test_constructor_rejects_invalid_identifiers(part, value):
    with pytest.raises(ValueError, match=f"is not a valid {part}"):
        Version(**{"major": 1, "minor": 2, "patch": 3, part: value})


@pytest.mark.parametrize(
    "kwargs",
    [
        {"prerelease": "rc.1", "build": "build.5"},
        {"prerelease": ""},
        {"build": ""},
        {"prerelease": "007"},
        {"prerelease": "rc.07"},
        {"prerelease": "٧"},
        {"prerelease": "²"},
        {"prerelease": -1},
        {"build": -1},
        {"prerelease": 4, "build": 5},
    ],
)
def test_constructor_keeps_existing_identifier_leniencies(kwargs):
    # Empty fields, leading zeros, and non-ASCII digits keep
    # their existing meaning; only malformed identifiers are rejected.
    Version(1, 2, 3, **kwargs)
