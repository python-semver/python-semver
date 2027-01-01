import pytest

from semver import Version, match


def test_should_match_simple():
    assert match("2.3.7", ">=2.3.6") is True


def test_should_no_match_simple():
    assert match("2.3.7", ">=2.3.8") is False


@pytest.mark.parametrize(
    "left,right,expected",
    [
        ("2.3.7", "!=2.3.8", True),
        ("2.3.7", "!=2.3.6", True),
        ("2.3.7", "!=2.3.7", False),
    ],
)
def test_should_match_not_equal(left, right, expected):
    assert match(left, right) is expected


@pytest.mark.parametrize(
    "left,right,expected",
    [
        ("2.3.7", "2.3.7", True),
        ("2.3.6", "2.3.6", True),
        ("2.3.7", "4.3.7", False),
    ],
)
def test_should_match_equal_by_default(left, right, expected):
    assert match(left, right) is expected


@pytest.mark.parametrize(
    "match_expr,expected",
    [
        (b">=2.3.6", True),
        (b">=2.3.8", False),
        (b"2.3.7", True),
        (bytearray(b">=2.3.6"), True),
        (memoryview(b">=2.3.6"), True),
    ],
)
def test_should_match_bytes_like_expression(match_expr, expected):
    # parse() and compare() accept bytes-like version strings, so match()
    # must accept a bytes-like expression instead of leaking an internal
    # TypeError from its string handling.
    assert Version.parse("2.3.7").match(match_expr) is expected


def test_should_raise_type_error_for_non_string_match_expression():
    with pytest.raises(TypeError, match="match_expr parameter should be"):
        Version.parse("2.3.7").match(237)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "left,right,expected",
    [
        ("2.3.7", "<2.4.0", True),
        ("2.3.7", ">2.3.5", True),
        ("2.3.7", "<=2.3.9", True),
        ("2.3.7", ">=2.3.5", True),
        ("2.3.7", "==2.3.7", True),
        ("2.3.7", "!=2.3.7", False),
    ],
)
def test_should_not_raise_value_error_for_expected_match_expression(
    left, right, expected
):
    assert match(left, right) is expected


@pytest.mark.parametrize(
    "left,right", [("2.3.7", "=2.3.7"), ("2.3.7", "~2.3.7"), ("2.3.7", "^2.3.7")]
)
def test_should_raise_value_error_for_unexpected_match_expression(left, right):
    with pytest.raises(ValueError):
        match(left, right)


@pytest.mark.parametrize("left,right", [("1.0.0", ""), ("1.0.0", "!")])
def test_should_raise_value_error_for_invalid_match_expression(left, right):
    with pytest.raises(ValueError):
        match(left, right)


@pytest.mark.parametrize(
    "left,right,expected",
    [
        # inclusive operators must include the boundary version itself
        ("2.3.7", ">=2.3.7", True),
        ("2.3.7", "<=2.3.7", True),
        # ... and must still exclude the other side
        ("2.3.7", ">=2.3.8", False),
        ("2.3.8", "<=2.3.7", False),
    ],
)
def test_should_match_inclusive_operators_at_the_boundary(left, right, expected):
    assert match(left, right) is expected
