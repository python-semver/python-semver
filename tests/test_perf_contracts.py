"""Contract tests for the optimized hot paths, proving the public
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


# --- __init__ fast path -------------------------------------------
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


# --- parse() positional construction -------------------------------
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


# --- slot-direct compare + lazy prerelease keys --------------------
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


# --- _comparator caching -------------------------------------------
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


# --- cached __hash__/__str__, explicit NAMES -----------------------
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


# --- regex-only is_valid + hoisted match table ---------------------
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


# --- internal _from_parts construction -----------------------------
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


# --- pickling on all protocols ---------------------------------------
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


# --- replace() fast path + next_version dispatch ---------------------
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


# --- copy protocol for an immutable type ----------------------------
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


# --- regex-free next_version -------------------------------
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


# --- split-based strict parse ------------------------------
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


# --- dispatch-free rich comparisons ------------------------
def test_rich_comparisons_all_operand_types():
    v = Version.parse("1.0.0")
    assert v < "2.0.0" and v <= "1.0.0" and v > "0.9.9" and v >= "1.0.0"
    with pytest.warns(DeprecationWarning):
        assert v == b"1.0.0"
    with pytest.raises(ValueError, match="not valid SemVer"):
        v < "junk"
    assert v.__eq__(v) and not v.__ne__(v)
    assert not (v < v) and (v <= v) and (v >= v) and not (v > v)


# --- slot-direct tuple/dict/getitem -----------------------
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


# --- review follow-ups (PR 528) ------------------------------------
def _reference_next_prerelease(version, token):
    """The regex-based algorithm on master, used as the oracle."""
    import re

    if version.prerelease:
        match = re.fullmatch(rf"{re.escape(token)}(\d+)", version.prerelease)
        if match:
            candidate = version.replace(
                prerelease=f"{token}{int(match.group(1)) + 1}", build=None
            )
            if candidate > version:
                return candidate
            return candidate.bump_patch().replace(prerelease=candidate.prerelease)
        if not (
            version.prerelease == token
            or version.prerelease.startswith(token + ".")
        ):
            candidate = version.replace(prerelease=f"{token}.1", build=None)
            if candidate > version:
                return candidate
            return version.bump_patch().bump_prerelease(token)
    return version.bump_prerelease(token, bump_when_empty=True)


@pytest.mark.parametrize(
    "start,token,expected",
    [
        ("1.2.3-alpha.gamma", "alpha.beta", "1.2.4-alpha.beta.1"),
        ("1.2.3-alpha.beta", "alpha.gamma", "1.2.3-alpha.gamma.1"),
        ("1.2.3-rc009", "rc", "1.2.3-rc10"),
        ("1.2.3-rc09", "rc", "1.2.3-rc10"),
        ("1.2.3-rc99", "rc", "1.2.4-rc100"),
    ],
)
def test_next_version_compares_whole_prerelease(start, token, expected):
    version = Version.parse(start)
    result = version.next_version("prerelease", token)
    assert str(result) == expected
    assert result > version


def test_next_version_matches_reference_algorithm():
    pres = [
        None, "rc.1", "rc.9", "rc9", "rc09", "rc009", "rc10", "rc99", "alpha",
        "alpha.gamma", "alpha.beta", "alpha.beta.2", "beta.11", "0", "9", "99",
    ]
    tokens = ["rc", "alpha", "alpha.beta", "alpha.gamma", "beta", "0", "x-y"]
    for pre in pres:
        for token in tokens:
            version = Version(1, 2, 3, pre, "build.5")
            got = version.next_version("prerelease", token)
            want = _reference_next_prerelease(version, token)
            assert got.to_tuple() == want.to_tuple(), (pre, token)
            assert got > version, (pre, token)


class RejectingInit(Version):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.major == 0:
            raise ValueError("major 0 not allowed")


class RejectingNew(Version):
    def __new__(cls, *args, **kwargs):
        if args and args[0] == 0:
            raise ValueError("major 0 not allowed")
        return super().__new__(cls)


@pytest.mark.parametrize("cls", [RejectingInit, RejectingNew])
def test_is_valid_honors_subclass_constructor(cls):
    assert cls.is_valid("1.2.3")
    assert not cls.is_valid("0.2.3")
    assert Version.is_valid("0.2.3")


def test_from_parts_runs_subclass_new():
    calls = []

    class CountingNew(Version):
        def __new__(cls, *args, **kwargs):
            calls.append(args)
            return super().__new__(cls)

    version = CountingNew.parse("1.2.3")
    calls.clear()
    version.bump_patch()
    version.replace(minor=5)
    version.next_version("prerelease")
    assert len(calls) == 3
    with pytest.raises(ValueError, match="major 0"):
        RejectingNew.parse("0.1.0")


class PickleWithPrivateSlot(Version):
    __slots__ = ("_PickleWithPrivateSlot__other", "__secret")

    def __init__(self, *args, secret=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.__secret = secret

    @property
    def secret(self):
        return self.__secret


@pytest.mark.parametrize("protocol", range(pickle.HIGHEST_PROTOCOL + 1))
def test_pickle_subclass_private_slot(protocol):
    version = PickleWithPrivateSlot(1, 2, 3, "rc.1", secret={"k": [1]})
    restored = pickle.loads(pickle.dumps(version, protocol))
    assert restored == version
    assert type(restored) is PickleWithPrivateSlot
    assert restored.secret == {"k": [1]}
    assert copy.deepcopy(version).secret == {"k": [1]}


class MutableParts(Version):
    __slots__ = ("_override",)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._override = None

    @property
    def major(self):
        return self._override if self._override is not None else self._major


def test_subclass_str_and_hash_are_not_cached():
    version = MutableParts(1, 2, 3)
    before_str, before_hash = str(version), hash(version)
    version._override = 7
    assert str(version) == "7.2.3"
    assert before_str == "1.2.3"
    assert hash(version) != before_hash
    assert hash(version) == hash(Version(7, 2, 3))


def test_exact_version_still_caches():
    version = Version(1, 2, 3, "rc.1")
    assert str(version) is str(version)
    hash(version)
    assert version._hash is not None and version._str is not None
