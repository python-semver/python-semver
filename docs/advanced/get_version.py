import os
from pathlib import Path

from semver.version import Version


def get_version(path: str | os.PathLike[str]) -> Version:
    """
    Construct a Version object from a file

    :param path: A text file only containing the semantic version
    :return: A :class:`Version` object containing the semantic
             version from the file.
    """
    version = Path(path).read_text(encoding="utf-8-sig").strip()
    return Version.parse(version)
