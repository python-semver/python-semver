"""Invariant tests (round 2, pass 17): ordering, hashing, roundtrips.

Deterministic and dependency-free: a seeded RNG builds a pool of
versions and the tests assert the contracts every caller relies on.
"""

import pickle
import random

import pytest

from semver import Version

_rng = random.Random(20261130)
_PRES = [None, "alpha", "alpha.1", "beta.2", "beta.11", "rc.1", "x-y-z.-", "0", "7"]
_BUILDS = [None, "build.1", "001", "exp.sha.5114f85"]


def _pool():
    out = []
    for _ in range(60):
        out.append(
            Version(
                _rng.randrange(4),
                _rng.randrange(6),
                _rng.randrange(8),
                _rng.choice(_PRES),
                _rng.choice(_BUILDS),
            )
        )
    return out


POOL = _pool()


def test_str_parse_roundtrip():
    for v in POOL:
        assert Version.parse(str(v)).to_tuple() == v.to_tuple()


def test_ordering_is_total_and_antisymmetric():
    for a in POOL:
        for b in POOL:
            assert (a < b) + (a == b) + (a > b) == 1
            assert (a <= b) == (b >= a)
            assert (a == b) == (b == a)


def test_hash_agrees_with_equality():
    for a in POOL:
        for b in POOL:
            if a == b:
                assert hash(a) == hash(b)


def test_compare_sign_agrees_with_operators():
    for a in POOL:
        for b in POOL:
            c = a.compare(b)
            assert (c < 0) == (a < b) and (c == 0) == (a == b) and (c > 0) == (a > b)


@pytest.mark.parametrize("method", ["bump_major", "bump_minor", "bump_patch"])
def test_bumps_are_strictly_greater(method):
    for v in POOL:
        assert getattr(v, method)() > v


def test_bump_prerelease_and_build_progress():
    for v in POOL:
        nxt = v.bump_prerelease()
        assert nxt.prerelease and nxt != v
        bld = v.bump_build()
        assert bld.build and bld.build != v.build and str(bld) != str(v)


def test_finalize_and_pickle_roundtrip():
    for v in POOL:
        f = v.finalize_version()
        assert f.prerelease is None and f.build is None and f >= v
        assert pickle.loads(pickle.dumps(v)).to_dict() == v.to_dict()


def test_replace_identity_and_match_self():
    for v in POOL:
        assert v.replace(**v.to_dict()) == v
        assert v.match(f">={v.finalize_version()}") or v.prerelease


def test_sorted_pool_is_nondecreasing():
    ordered = sorted(POOL)
    assert all(a <= b for a, b in zip(ordered, ordered[1:], strict=False))
