import pytest
from semverwithvprefix import SemVerWithVPrefix


@pytest.mark.parametrize("version", ["", "1.2.3", "v", "V"])
def test_prefix_example_rejects_invalid_versions(version):
    with pytest.raises(ValueError):
        SemVerWithVPrefix.parse(version)


@pytest.mark.parametrize("version", ["", "1.2.3", "v", "V"])
def test_prefix_example_reports_invalid_versions(version):
    assert SemVerWithVPrefix.is_valid(version) is False


@pytest.mark.parametrize("version", ["v1", "V1.2", "v1.2.3", "v1.2.3-alpha+build"])
def test_prefix_example_accepts_valid_versions(version):
    assert isinstance(SemVerWithVPrefix.parse(version), SemVerWithVPrefix)
    assert SemVerWithVPrefix.is_valid(version) is True


@pytest.mark.parametrize("tag", ["v1.2.3", "V1.2"])
def test_prefix_example_matches_bare_tags_like_explicit_equality(tag):
    version = SemVerWithVPrefix.parse("v1.2.3")
    expected = version.match("==" + tag)
    try:
        result = version.match(tag)
    except ValueError as error:
        result = error
    assert result is expected
