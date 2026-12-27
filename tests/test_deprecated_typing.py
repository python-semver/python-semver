from argparse import ArgumentParser
from typing import assert_type

import pytest

import semver
from semver._deprecated import deprecated


def test_deprecated_signatures() -> None:
    @deprecated
    def identity(value: int) -> int:
        return value

    with pytest.warns(DeprecationWarning):
        assert assert_type(identity(42), int) == 42
    with pytest.warns(DeprecationWarning):
        assert_type(semver.createparser(), ArgumentParser)
    with pytest.warns(PendingDeprecationWarning):
        assert assert_type(semver.compare("1.0.0", "2.0.0"), int) == -1
