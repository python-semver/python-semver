from typing import assert_type

from semver.cli import createparser, process


def test_process_result() -> None:
    parser = createparser()
    result = process(parser.parse_args(["check", "1.2.3"]))
    assert_type(result, str | None)
    assert result is None
    assert process(parser.parse_args(["compare", "1.0.0", "2.0.0"])) == "-1"
