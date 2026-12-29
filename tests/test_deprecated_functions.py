import os
import subprocess
import sys
import warnings
from argparse import Namespace
from pathlib import Path

import pytest

import semver
from semver import (
    parse,
    parse_version_info,
    match,
    max_ver,
    min_ver,
    format_version,
    bump_major,
    bump_minor,
    bump_patch,
    bump_prerelease,
    bump_build,
    finalize_version,
    replace,
    cmd_bump,
    cmd_compare,
    cmd_check,
    cmd_nextver,
    createparser,
    process,
    main,
)
from semver._deprecated import deprecated


@pytest.mark.parametrize(
    "func, args, kwargs",
    [
        (bump_build, ("1.2.3",), {}),
        (bump_major, ("1.2.3",), {}),
        (bump_minor, ("1.2.3",), {}),
        (bump_patch, ("1.2.3",), {}),
        (bump_prerelease, ("1.2.3",), {}),
        (format_version, (3, 4, 5), {}),
        (finalize_version, ("1.2.3-rc.5",), {}),
        (match, ("1.0.0", ">=1.0.0"), {}),
        (parse, ("1.2.3",), {}),
        (parse_version_info, ("1.2.3",), {}),
        (replace, ("1.2.3",), dict(major=2, patch=10)),
        (max_ver, ("1.2.3", "1.2.4"), {}),
        (min_ver, ("1.2.3", "1.2.4"), {}),
        (cmd_bump, (Namespace(bump="major", version="1.2.3"),), {}),
        (cmd_compare, (Namespace(version1="1.2.3", version2="2.1.3"),), {}),
        (cmd_check, (Namespace(version="1.2.3"),), {}),
        (cmd_nextver, (Namespace(version="1.2.3", part="major"),), {}),
        (createparser, (), {}),
        (
            process,
            (Namespace(func=cmd_compare, version1="1.2.3", version2="2.1.3"),),
            {},
        ),
        (main, (["bump", "major", "1.2.3"],), {}),
    ],
)
def test_should_raise_deprecation_warnings(func, args, kwargs):
    with pytest.warns(
        DeprecationWarning, match=r"Function 'semver.[_a-zA-Z]+' is deprecated."
    ) as record:
        func(*args, **kwargs)
        if not record:
            pytest.fail("Expected a DeprecationWarning for {}".format(func.__name__))
    assert len(record), "Expected one DeprecationWarning record"


@pytest.mark.parametrize("helper, builtin", [(min_ver, min), (max_ver, max)])
def test_version_selection_warning_recommends_parsing(helper, builtin):
    ver1, ver2 = "1.2.9", "1.2.10"
    with pytest.warns(DeprecationWarning) as record:
        result = helper(ver1, ver2)

    assert result != builtin(ver1, ver2)
    assert result == str(builtin(map(semver.Version.parse, (ver1, ver2))))
    replacement = f"str({builtin.__name__}(map(semver.Version.parse, (ver1, ver2))))"
    assert replacement in str(record[0].message)


def test_deprecated_deco_without_argument():
    @deprecated
    def mock_func():
        return True

    with pytest.deprecated_call():
        assert mock_func()


def test_deprecated_message_uses_the_remove_text():
    @deprecated(remove="Gone in 99.")
    def mock_func():
        return True

    with pytest.warns(DeprecationWarning) as record:
        mock_func()
    msg = str(record[0].message)
    assert "Gone in 99." in msg
    assert "will be removed in semver 3" not in msg


def test_deprecated_message_names_the_function_when_no_replacement_given():
    @deprecated(version="2.10.0")
    def mock_func():
        return True

    with pytest.warns(DeprecationWarning) as record:
        mock_func()
    msg = str(record[0].message)
    assert "Use the respective 'semver.Version." in msg
    assert msg.endswith(".mock_func' instead.")


def test_deprecation_warning_is_shown_by_default_when_called_from_main():
    # PEP 565: Python shows a DeprecationWarning by default when code
    # in __main__ calls the deprecated function directly.
    src = str(Path(semver.__file__).parent.parent)
    code = (
        f"import sys; sys.path.insert(0, {src!r}); import semver; semver.parse('1.2.3')"
    )
    env = {key: value for key, value in os.environ.items() if key != "PYTHONWARNINGS"}

    result = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, env=env
    )

    assert result.returncode == 0, result.stderr
    assert "DeprecationWarning: Function 'semver.parse' is deprecated." in result.stderr


def test_deprecation_warning_matches_a_filter_for_the_calling_module():
    caller = {"__name__": "semver_test_caller", "parse": parse}
    code = compile("parse('1.2.3')", "<semver_test_caller>", "exec")
    with warnings.catch_warnings():
        warnings.filterwarnings(
            "error", category=DeprecationWarning, module="semver_test_caller"
        )
        with pytest.raises(DeprecationWarning):
            exec(code, caller)


def test_deprecation_warning_is_shown_once_per_call_site_with_default_action():
    with warnings.catch_warnings(record=True) as record:
        warnings.simplefilter("default")
        for _ in range(3):
            parse("1.2.3")

    assert len(record) == 1
