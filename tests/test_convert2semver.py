import pytest
from convert2semver import convert2semver
from packaging.version import Version as PyPIVersion


@pytest.mark.parametrize(
    "pypi, expected",
    [
        ("3", "3.0.0"),
        ("3.2", "3.2.0"),
        ("0!1.2.3", "1.2.3"),
        ("1.2.3", "1.2.3"),
        ("2.1.6rc5", "2.1.6-rc5"),
        ("2.1.6.pre5", "2.1.6-rc5"),
        ("2.1.6a0", "2.1.6-a0"),
        ("3.0.0.dev2", "3.0.0+dev2"),
        ("3.0.0.dev0", "3.0.0+dev0"),
        ("1.0.0a1.dev3", "1.0.0-a1+dev3"),
    ],
)
def test_convert2semver_converts_supported_versions(pypi, expected):
    assert str(convert2semver(PyPIVersion(pypi))) == expected


@pytest.mark.parametrize(
    "pypi",
    [
        "1!1.2.3",
        "1.2.3.post1",
        "1.2.3.post0",
        "1!1.2.3.post1",
        "1.2.3.4",
        "1.2.3+local",
    ],
)
def test_convert2semver_rejects_unsupported_versions(pypi):
    with pytest.raises(ValueError):
        convert2semver(PyPIVersion(pypi))
