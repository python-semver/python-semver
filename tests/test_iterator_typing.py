from collections.abc import Iterator

from semver import Version


def test_version_iterator() -> None:
    version = Version.parse("1.2.3-rc.4+test")
    parts: Iterator[int | str | None] = iter(version)
    assert next(parts) == 1
    assert tuple(parts) == (2, 3, "rc.4", "test")
