"""Regression tests added by the 10x betterment loop.

Each pass that changes a hot path adds tests here proving the public
contract (values, errors, error types) is unchanged.
"""

import copy
import pickle

import pytest

from semver import Version


class PickleWithExtraSlot(Version):
    __slots__ = ("extra_slot",)


class PickleWithDict(Version):
    pass


class PickleWithStringSlot(Version):
    __slots__ = "only_slot"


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
    versions = [Version.parse(text) for text in reversed(chain)]
    assert [str(v) for v in sorted(versions)] == chain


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


# --- Pass 5: cached __hash__/__str__, explicit NAMES -----------------------
def test_names_unchanged():
    assert Version.NAMES == ("major", "minor", "patch", "prerelease", "build")


def test_hash_and_str_caches_consistent():
    v = Version.parse("1.2.3-rc.1+b.2")
    assert hash(v) == hash(Version.parse("1.2.3-rc.1+other"))
    assert hash(v) == hash(v)
    assert str(v) == str(v) == "1.2.3-rc.1+b.2"
    assert len({v, Version.parse("1.2.3-rc.1")}) == 1
    assert hash(Version(1, 0, 0, "007")) == hash(Version(1, 0, 0, "7"))


def test_cache_slots_default_for_bare_instance():
    # Simulates unpickling a pickle created before the cache slots existed.
    v = object.__new__(Version)
    v._major, v._minor, v._patch, v._prerelease, v._build = 1, 2, 3, None, None
    assert str(v) == "1.2.3"
    assert hash(v) == hash(Version(1, 2, 3))


def test_reinit_invalidates_caches():
    v = Version(1, 0, 0)
    assert str(v) == "1.0.0"
    v.__init__(2, 0, 0)
    assert str(v) == "2.0.0"
    assert hash(v) == hash(Version(2, 0, 0))


# --- Pass 6: regex-only is_valid + hoisted match table ---------------------
def test_is_valid_contract_unchanged():
    assert Version.is_valid("1.2.3-rc.1+b.2")
    assert Version.is_valid(b"1.2.3")
    assert not Version.is_valid("1.2")
    assert not Version.is_valid(b"\xff\xfe")
    assert not Version.is_valid("1.2.3+" + "a" * 300)
    with pytest.raises(TypeError):
        Version.is_valid(123)


def test_is_valid_uses_subclass_parse_override():
    class VPrefixed(Version):
        @classmethod
        def parse(cls, version, optional_minor_and_patch=False):
            return super().parse(version[1:], optional_minor_and_patch)

    assert VPrefixed.is_valid("v1.2.3")
    assert not VPrefixed.is_valid("vx.y.z")


def test_match_operators_unchanged():
    v = Version.parse("2.0.0")
    assert v.match(">1.0.0") and v.match(">=2.0.0") and v.match("==2.0.0")
    assert v.match("!=1.0.0") and v.match("<3.0.0") and v.match("<=2.0.0")
    assert v.match("2.0.0")
    with pytest.raises(ValueError):
        v.match("~2.0.0")


# --- Pass 7: internal _from_parts construction -----------------------------
def test_bumps_use_custom_init_subclass():
    class Counting(Version):
        calls = 0

        def __init__(self, *args, **kwargs):
            type(self).calls += 1
            super().__init__(*args, **kwargs)

    v = Counting(1, 2, 3)
    Counting.calls = 0
    assert str(v.bump_patch()) == "1.2.4"
    assert Counting.calls == 1
    assert str(Counting.parse("1.2.3")) == "1.2.3"
    assert Counting.calls == 2


def test_bump_at_max_length_still_raises():
    v = Version(1, 0, 0, "a" * 249)
    assert len(str(v)) == Version.MAX_LENGTH
    with pytest.raises(ValueError, match="maximum length"):
        v.bump_prerelease()
    with pytest.raises(ValueError, match="maximum length"):
        v.bump_build()


def test_from_parts_huge_values_fall_back():
    v = Version.parse("9" * 100 + ".0.0")
    assert v.bump_minor().minor == 1
    assert str(v.finalize_version()) == str(v)


# --- Pass 8: pickling on all protocols ---------------------------------------
@pytest.mark.parametrize("protocol", range(pickle.HIGHEST_PROTOCOL + 1))
def test_pickle_all_protocols(protocol):
    v = Version.parse("1.2.3-rc.1+b.5")
    loaded = pickle.loads(pickle.dumps(v, protocol))
    assert loaded == v
    assert str(loaded) == "1.2.3-rc.1+b.5"
    assert hash(loaded) == hash(v)


def test_unpickle_legacy_state_shape():
    # State as produced before __getstate__ existed (protocol >= 2).
    v = object.__new__(Version)
    v.__setstate__(
        (
            None,
            {
                "_major": 3,
                "_minor": 2,
                "_patch": 1,
                "_prerelease": "rc.1",
                "_build": None,
            },
        )
    )
    assert str(v) == "3.2.1-rc.1"


def test_pickle_subclass_with_dict_and_slots():
    v = PickleWithExtraSlot(1, 2, 3)
    loaded = pickle.loads(pickle.dumps(v, 0))  # extra_slot unset: skipped
    assert str(loaded) == "1.2.3"
    v.extra_slot = "x"
    assert pickle.loads(pickle.dumps(v, 2)).extra_slot == "x"

    w = PickleWithDict(1, 0, 0)
    w.note = "hi"
    assert pickle.loads(pickle.dumps(w, 0)).note == "hi"

    s = PickleWithStringSlot(1, 0, 0)
    s.only_slot = 7
    assert pickle.loads(pickle.dumps(s, 0)).only_slot == 7


# --- Pass 9: replace() fast path + next_version dispatch ---------------------
def test_replace_contract_unchanged():
    v = Version.parse("1.2.3-rc.1+b.1")
    assert str(v.replace(patch=9)) == "1.2.9-rc.1+b.1"
    assert str(v.replace(prerelease=5)) == "1.2.3-5+b.1"
    assert str(v.replace(major="4")) == "4.2.3-rc.1+b.1"
    assert str(v.replace()) == str(v)
    with pytest.raises(ValueError, match="is negative"):
        v.replace(major=-1)
    with pytest.raises(
        TypeError, match=r"replace\(\) got 1 unexpected keyword argument"
    ):
        v.replace(unknown=1)
    with pytest.raises(TypeError):
        v.replace(major=object())


def test_next_version_dispatch_unchanged():
    v = Version.parse("1.2.3")
    assert v.next_version("major") == v.bump_major()
    assert v.next_version("minor") == v.bump_minor()
    assert v.next_version("patch") == v.bump_patch()
    assert str(v.next_version("prerelease")) == "1.2.4-rc.1"


# --- Pass 10: copy protocol for an immutable type ----------------------------
def test_copy_of_exact_version_is_self():
    v = Version.parse("1.2.3-rc.1+b.1")
    assert copy.copy(v) is v
    assert copy.deepcopy(v) is v


def test_copy_of_subclass_copies_state():
    w = PickleWithDict(1, 0, 0)
    w.note = ["a"]
    shallow = copy.copy(w)
    assert shallow is not w and shallow == w and shallow.note is w.note
    deep = copy.deepcopy(w)
    assert deep is not w and deep == w and deep.note == w.note
    assert deep.note is not w.note

    s = PickleWithExtraSlot(1, 0, 0)
    s.extra_slot = ["b"]
    assert copy.copy(s).extra_slot is s.extra_slot
    assert copy.deepcopy(s).extra_slot is not s.extra_slot


# --- Round 2, Pass 11: regex-free next_version -------------------------------
@pytest.mark.parametrize(
    "start,token,expected",
    [
        ("1.2.3-rc.1", "rc", "1.2.3-rc.2"),
        ("1.2.3-rc9", "rc", "1.2.4-rc10"),
        ("1.2.3-rc8", "rc", "1.2.3-rc9"),
        ("1.2.3-rc.1", "alpha", "1.2.4-alpha.1"),
        ("1.2.3-alpha.1", "rc", "1.2.3-rc.1"),
        ("1.2.3", "rc", "1.2.4-rc.1"),
    ],
)
def test_next_version_prerelease_grid(start, token, expected):
    assert str(Version.parse(start).next_version("prerelease", token)) == expected


def test_next_version_always_greater_grid():
    pres = [None, "rc.1", "rc.9", "rc9", "rc10", "alpha", "beta.11", "0", "9", "99"]
    for pre in pres:
        for tok in ["rc", "alpha", "beta", "a", "0", "9", "x-y", "rc.x"]:
            v = Version(1, 2, 3, pre)
            assert v.next_version("prerelease", tok) > v, (pre, tok)


# --- Round 2, Pass 12: split-based strict parse ------------------------------
@pytest.mark.parametrize(
    "text,valid",
    [
        ("1.0.0-x-y-z.-", True),
        ("1.0.0-alpha+001", True),
        ("1.2.3-01", False),
        ("1.2.3-a..b", False),
        ("1.2.3-a+b+c", False),
        ("1.2.3-a_b", False),
        ("01.2.3", False),
        ("1.2.3-00", False),
    ],
)
def test_split_parse_agrees_with_regex(text, valid):
    # Grammar corpus: parse() verdicts must match the spec examples.
    assert Version.is_valid(text) is valid
    if valid:
        assert str(Version.parse(text)) == text
    else:
        with pytest.raises(ValueError, match="not valid SemVer"):
            Version.parse(text)


def test_parse_with_overridden_regex_uses_named_groups():
    import re

    class CustomPattern(Version):
        _REGEX = re.compile(
            r"^(?P<major>\d+)\.(?P<minor>\d+)\.(?P<patch>\d+)"
            r"(?:-(?P<prerelease>[0-9A-Za-z.-]+))?"
            r"(?:\+(?P<build>[0-9A-Za-z.-]+))?\Z"
        )

    assert str(CustomPattern.parse("01.2.3-x+y")) == "1.2.3-x+y"


# --- Round 2, Pass 13: dispatch-free rich comparisons ------------------------
def test_rich_comparisons_all_operand_types():
    v = Version.parse("1.0.0")
    assert v < "2.0.0" and v <= "1.0.0" and v > "0.9.9" and v >= "1.0.0"
    with pytest.warns(DeprecationWarning):
        assert v == b"1.0.0"
    with pytest.raises(ValueError, match="not valid SemVer"):
        v < "junk"
    assert v.__eq__(v) and not v.__ne__(v)
    assert not (v < v) and (v <= v) and (v >= v) and not (v > v)


# --- Round 2, Pass 14: slot-direct tuple/dict/getitem -----------------------
def test_slot_direct_accessors_unchanged():
    v = Version.parse("1.2.3-rc.1+b.5")
    assert v.to_tuple() == (1, 2, 3, "rc.1", "b.5")
    assert list(v.to_dict()) == ["major", "minor", "patch", "prerelease", "build"]
    assert [v[i] for i in range(5)] == [1, 2, 3, "rc.1", "b.5"]
    assert v[True] == 2
    assert v[1:3] == (2, 3)
    with pytest.raises(IndexError):
        Version(1, 2, 3)[3]
    with pytest.raises(IndexError):
        v[-1]
    with pytest.raises(IndexError):
        v[9]
