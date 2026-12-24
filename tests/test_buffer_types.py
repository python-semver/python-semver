import pytest

from semver import Version


@pytest.mark.parametrize("buffer_type", [bytes, bytearray, memoryview])
def test_should_parse_buffer_types(buffer_type) -> None:
    version = Version.parse(buffer_type(b"1.2.3-rc.1+build.4"))
    assert version == Version(1, 2, 3, "rc.1", "build.4")


@pytest.mark.parametrize("buffer_type", [bytes, bytearray, memoryview])
def test_should_parse_buffer_types_with_optional_parts(buffer_type) -> None:
    version = Version.parse(buffer_type(b"1.2"), optional_minor_and_patch=True)
    assert version == Version(1, 2, 0)


@pytest.mark.parametrize("buffer_type", [bytes, bytearray, memoryview])
@pytest.mark.parametrize(
    "text, expected",
    [(b"1.2.3", True), (b"1.2", False), (b"1.2.3-\xff", False)],
)
def test_should_validate_buffer_types(buffer_type, text, expected) -> None:
    assert Version.is_valid(buffer_type(text)) is expected


@pytest.mark.parametrize("buffer_type", [bytes, bytearray, memoryview])
def test_should_reject_oversized_buffer_types_in_parse(buffer_type) -> None:
    text = b"1.2.3-" + b"a" * Version.MAX_LENGTH
    with pytest.raises(ValueError, match="maximum length"):
        Version.parse(buffer_type(text))
    assert Version.is_valid(buffer_type(text)) is False


@pytest.mark.parametrize("buffer_type", [bytes, bytearray, memoryview])
def test_should_check_buffer_length_before_decoding(buffer_type) -> None:
    oversized = buffer_type(b"1" * Version.MAX_LENGTH + b"\xff")
    with pytest.raises(ValueError, match="maximum length"):
        Version.parse(oversized)
    with pytest.raises(UnicodeDecodeError):
        Version.parse(buffer_type(b"1.2.3-\xff"))


@pytest.mark.parametrize("buffer_type", [bytes, bytearray, memoryview])
def test_should_compare_with_buffer_types(buffer_type) -> None:
    version = Version(1, 2, 3)
    assert version.compare(buffer_type(b"1.2.4")) == -1
    assert version < buffer_type(b"1.2.4")


def test_should_accept_buffer_types_in_annotations() -> None:
    parts = Version(memoryview(b"1"), bytearray(b"2"), b"3", memoryview(b"rc.1"))
    assert Version.parse(memoryview(b"1.2.3-rc.1")) == parts
    assert Version.parse(bytearray(b"1.2.3-rc.1")) == parts
    assert Version.is_valid(memoryview(b"1.2.3"))
    assert Version("1") == Version(1)
