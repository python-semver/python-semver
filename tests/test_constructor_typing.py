from semver import Version


def test_version_parts_as_text_and_bytes() -> None:
    assert Version("1", b"2", bytearray(b"3")) == Version(1, 2, 3)


def test_version_prerelease_and_build_as_bytearray() -> None:
    version = Version(1, prerelease=bytearray(b"rc.1"), build=bytearray(b"b.2"))
    assert str(version) == "1.0.0-rc.1+b.2"
