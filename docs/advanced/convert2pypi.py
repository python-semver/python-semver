import re

from packaging.version import Version as PyPIVersion

from semver import Version


def convert2pypi(ver: Version) -> PyPIVersion:
    """Convert a semver version with optional prerelease and dev suffixes.

    :raises ValueError: if a suffix does not fit the mapping
    """
    pre = ver.prerelease or ""
    build = ver.build or ""
    if pre and not re.fullmatch(r"(?:a|b|rc)\.?[0-9]+", pre):
        raise ValueError("Can't convert this prerelease to a PyPI prerelease")
    if build and not re.fullmatch(r"dev[0-9]+", build):
        raise ValueError("Can't convert this build to a PyPI development release")
    return PyPIVersion(f"{ver.finalize_version()}{pre}{build}")
