import pytest
from convert2pypi import convert2pypi
from packaging.version import Version as PyPIVersion

from semver import Version


@pytest.mark.parametrize(
    "semver, expected",
    [
        ("1.2.3", "1.2.3"),
        ("1.2.3-rc1", "1.2.3rc1"),
        ("1.2.3+dev0", "1.2.3.dev0"),
        ("1.2.3-a.1+dev3", "1.2.3a1.dev3"),
    ],
)
def test_convert2pypi_preserves_version_parts(semver, expected):
    assert convert2pypi(Version.parse(semver)) == PyPIVersion(expected)


@pytest.mark.parametrize("semver", ["1.2.3-4", "1.2.3+42", "1.2.3-rc.1+4"])
def test_convert2pypi_rejects_ambiguous_numbers(semver):
    with pytest.raises(ValueError):
        convert2pypi(Version.parse(semver))
