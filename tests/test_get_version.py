import warnings

import pytest
from get_version import get_version


@pytest.mark.parametrize("to_path", [str, lambda path: path])
@pytest.mark.parametrize("encoding", ["utf-8", "utf-8-sig"])
def test_get_version_reads_the_version_from_a_file(tmp_path, to_path, encoding):
    path = tmp_path / "VERSION"
    path.write_text("1.2.3-rc.1+build.5\n", encoding=encoding)

    version = get_version(to_path(path))

    assert version.to_tuple() == (1, 2, 3, "rc.1", "build.5")


def test_get_version_closes_the_file(tmp_path):
    path = tmp_path / "VERSION"
    path.write_text("1.2.3\n", encoding="utf-8")

    with warnings.catch_warnings(record=True) as record:
        warnings.simplefilter("always", ResourceWarning)
        get_version(path)

    assert not [w for w in record if issubclass(w.category, ResourceWarning)]
