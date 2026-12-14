"""Version handling by a semver compatible version class."""

import operator
import re
import unicodedata
import warnings
from functools import wraps
from typing import (
    Any,
    Callable,
    ClassVar,
    Collection,
    Dict,
    Final,
    Iterable,
    Optional,
    Pattern,
    SupportsIndex,
    SupportsInt,
    Tuple,
    Type,
    TypeVar,
    Union,
    cast,
)

from ._types import (
    String,
    VersionDict,
    VersionIterator,
    VersionPart,
    VersionTuple,
)

try:
    from fast_semver_rs_backend import parse_parts as _native_parse_parts
except ImportError:  # optional backend is deliberately absent on the default path
    _native_parse_parts = None

# These types are required here because of circular imports
Comparable = Union["Version", Dict[str, VersionPart], Collection[VersionPart], str]
Comparator = Callable[["Version", Comparable], bool]

T = TypeVar("T", bound="Version")
T_cmp = TypeVar("T_cmp", tuple, str, int)


def _comparator(operator: Comparator) -> Comparator:
    """Wrap a Version binary op method in a type-check."""
    is_equality = getattr(operator, "__name__", None) in ("__eq__", "__ne__")
    string_types = String.__args__  # type: ignore
    types_by_cls: dict[type, tuple] = {}

    @wraps(operator)
    def wrapper(self: "Version", other: Comparable) -> bool:
        cls = type(self)
        if isinstance(other, cls):
            return operator(self, other)
        comparable_types = types_by_cls.get(cls)
        if comparable_types is None:
            comparable_types = (cls, dict, tuple, list, *string_types)
            types_by_cls[cls] = comparable_types
        if not isinstance(other, comparable_types):
            return NotImplemented
        if is_equality and isinstance(other, (str, bytes, tuple, list)):
            warnings.warn(
                "Equality comparisons between Version and strings, tuples or lists "
                "are deprecated and will be removed in semver 4; convert strings "
                "with Version.parse() and tuples with Version(*parts). "
                "See details in issue #506.",
                DeprecationWarning,
                stacklevel=2,
            )
        if isinstance(other, (dict, tuple, list)):
            # A collection that cannot construct a comparable version is
            # not a valid comparison operand.  Return NotImplemented
            # instead of leaking conversion errors from __init__.
            try:
                other = cls(**other) if isinstance(other, dict) else cls(*other)
            except (TypeError, ValueError, OverflowError):
                return NotImplemented
        if isinstance(other, (str, bytes)):
            # Convert here so the wrapped dunder always receives a
            # Version and can skip compare()'s operand dispatch.
            other = cls.parse(other)
        return operator(self, other)

    return wrapper


def _cmp(a: T_cmp, b: T_cmp) -> int:
    """Return negative if a<b, zero if a==b, positive if a>b."""
    return (a > b) - (a < b)


#: For each match operator, the compare() results that satisfy it.
_MATCH_POSSIBILITIES: Final = {
    ">": (1,),
    "<": (-1,),
    "==": (0,),
    "!=": (-1, 1),
    ">=": (0, 1),
    "<=": (-1, 0),
}


class Version:
    """
    A semver compatible version class.

    See specification at https://semver.org.

    :cvar MAX_LENGTH: maximum number of characters in a version string.
    :param major: version when you make incompatible API changes.
    :param minor: version when you add functionality in a backwards-compatible manner.
    :param patch: version when you make backwards-compatible bug fixes.
    :param prerelease: an optional prerelease string
    :param build: an optional build string
    :raises ValueError: if a numeric part is negative or the version exceeds
        :attr:`MAX_LENGTH`

    .. versionchanged:: 3.2.1

       Negative fractional numeric version parts now raise
       :exc:`ValueError` instead of being silently truncated to zero.
    """

    # _hash/_str are lazy caches (Version is immutable), not version parts.
    __slots__ = (
        "_major",
        "_minor",
        "_patch",
        "_prerelease",
        "_build",
        "_hash",
        "_str",
    )

    _hash: int | None
    _str: str | None

    #: The names of the different parts of a version
    NAMES: ClassVar[Tuple[str, ...]] = (
        "major",
        "minor",
        "patch",
        "prerelease",
        "build",
    )
    """The names of the different parts of a version."""

    MAX_LENGTH: Final[int] = 255
    """Maximum length of characters of a version input string.

       .. versionadded:: 3.1.3
    """

    #: Regex for number in a build
    _LAST_NUMBER: ClassVar[Pattern[str]] = re.compile(r"(\d+)")
    #: Regex for number in a prerelease
    _LAST_PRERELEASE: ClassVar[Pattern[str]] = re.compile(r"^(.*\.)?(\d+)$")
    #: Regex for a single valid alphanumeric prerelease identifier
    _PRERELEASE_IDENTIFIER: ClassVar[Pattern[str]] = re.compile(
        r"0|[1-9]\d*|\d*[a-zA-Z-][0-9a-zA-Z-]*", re.ASCII
    )
    #: Regex for a single valid build identifier
    _BUILD_IDENTIFIER: ClassVar[Pattern[str]] = re.compile(
        r"[0-9a-zA-Z-]+", re.ASCII
    )
    #: Regex template for a semver version
    _REGEX_TEMPLATE: ClassVar[
        str
    ] = rf"""
            ^
            (?P<major>0|[1-9]\d*)
            (?:
                \.
                (?P<minor>0|[1-9]\d*)
                (?:
                    \.
                    (?P<patch>0|[1-9]\d*)
                ){{opt_patch}}
            ){{opt_minor}}
            (?:-(?P<prerelease>
                (?:{_PRERELEASE_IDENTIFIER.pattern})
                (?:\.(?:{_PRERELEASE_IDENTIFIER.pattern}))*
            ))?
            (?:\+(?P<build>
                (?:{_BUILD_IDENTIFIER.pattern})
                (?:\.(?:{_BUILD_IDENTIFIER.pattern}))*
            ))?
            \Z
        """
    #: Regex for a semver version
    _REGEX: ClassVar[Pattern[str]] = re.compile(
        _REGEX_TEMPLATE.format(opt_patch="", opt_minor=""),
        re.VERBOSE | re.ASCII,
    )
    #: Regex for a semver version that might be shorter
    _REGEX_OPTIONAL_MINOR_AND_PATCH: ClassVar[Pattern[str]] = re.compile(
        _REGEX_TEMPLATE.format(opt_patch="?", opt_minor="?"),
        re.VERBOSE | re.ASCII,
    )

    def __init__(
        self,
        major: SupportsInt,
        minor: SupportsInt = 0,
        patch: SupportsInt = 0,
        prerelease: Optional[Union[String, int]] = None,
        build: Optional[Union[String, int]] = None,
    ):
        # Fast path for the common case of plain ints and short strings.
        # The bounds below are provably within MAX_LENGTH (at most
        # 27 digits + 2 dots + 220 metadata chars + 2 separators = 251),
        # so the general length machinery underneath can be skipped.
        # Every other input keeps the exact original validation.
        if (
            self.MAX_LENGTH == 255
            and type(major) is int
            and type(minor) is int
            and type(patch) is int
            and (prerelease is None or type(prerelease) is str)
            and (build is None or type(build) is str)
            and len(prerelease or "") <= 255
            and len(build or "") <= 255
            and -1_000_000_000 < major < 1_000_000_000
            and -1_000_000_000 < minor < 1_000_000_000
            and -1_000_000_000 < patch < 1_000_000_000
        ):
            if major < 0:
                raise ValueError(
                    "'major' is negative. Version numbers must be non-negative."
                )
            if minor < 0:
                raise ValueError(
                    "'minor' is negative. Version numbers must be non-negative."
                )
            if patch < 0:
                raise ValueError(
                    "'patch' is negative. Version numbers must be non-negative."
                )
            if (
                major < 1_000_000_000
                and minor < 1_000_000_000
                and patch < 1_000_000_000
                and len(prerelease or "") + len(build or "") <= 220
            ):
                self._major = major
                self._minor = minor
                self._patch = patch
                self._prerelease = prerelease
                self._build = build
                self._hash = None
                self._str = None
                return
        length_error = (
            f"Version string exceeds maximum length of {self.MAX_LENGTH} characters"
        )
        # Reject integers with more than MAX_LENGTH decimal digits without
        # converting them to strings; the combined length is checked below.
        numeric_limit = 10 ** self.MAX_LENGTH
        # Check built-in inputs before int()/str() can perform costly conversions.
        for value in (major, minor, patch, prerelease, build):
            if isinstance(value, (str, bytes)) and len(value) > self.MAX_LENGTH:
                raise ValueError(length_error)
            if isinstance(value, int) and (
                value >= numeric_limit or value <= -numeric_limit
            ):
                raise ValueError(length_error)

        # Build a dictionary of the arguments except prerelease and build
        original_parts = {"major": major, "minor": minor, "patch": patch}
        version_parts = {name: int(value) for name, value in original_parts.items()}

        # Custom __int__ methods can return huge integers, so check the converted
        # values too before rendering them for the combined-length calculation.
        for name, value in version_parts.items():
            original = original_parts[name]
            is_negative = value < 0
            # For built-in integers and integer strings, int() preserves the sign.
            # Other inputs can lose it, e.g. int(-0.5) is zero.
            if not is_negative and type(original) not in (int, str, bytes):
                try:
                    is_negative = original < 0  # type: ignore[operator]
                except TypeError:
                    is_negative = False  # SupportsInt does not require ordering.
            if is_negative:
                raise ValueError(
                    f"{name!r} is negative. Version numbers must be non-negative."
                )
            if value >= numeric_limit:
                raise ValueError(length_error)

        # Decode bytes like parse() does; str() would keep the b'...' repr.
        if isinstance(prerelease, bytes):
            prerelease = prerelease.decode("UTF-8")
        if isinstance(build, bytes):
            build = build.decode("UTF-8")
        prerelease = None if prerelease is None else str(prerelease)
        build = None if build is None else str(build)
        # Individually bounded parts can still exceed the total limit together.
        # Count both dots and, for nonempty metadata, its '-' or '+' separator.
        # Avoid str(self): subclasses may override it, and fields are not yet set.
        length = sum(len(str(value)) for value in version_parts.values()) + 2
        for identifier in (prerelease, build):
            if identifier:
                length += len(identifier) + 1
        if length > self.MAX_LENGTH:
            raise ValueError(length_error)

        self._major = version_parts["major"]
        self._minor = version_parts["minor"]
        self._patch = version_parts["patch"]
        self._prerelease = prerelease
        self._build = build
        self._hash = None
        self._str = None

    @classmethod
    def _from_parts(
        cls: type[T],
        major: int,
        minor: int,
        patch: int,
        prerelease: str | None = None,
        build: str | None = None,
    ) -> T:
        """Construct from parts an internal caller already validated.

        Falls back to the full __init__ validation whenever the fast
        construction cannot prove the result valid: a subclass with a
        custom __init__, a non-default MAX_LENGTH, or parts near the
        length limit (where a bump may legitimately overflow it).
        """
        if (
            cls.__init__ is Version.__init__  # type: ignore[misc]
            and cls.MAX_LENGTH == 255
            and 0 <= major < 1_000_000_000
            and 0 <= minor < 1_000_000_000
            and 0 <= patch < 1_000_000_000
            and len(prerelease or "") + len(build or "") <= 220
        ):
            self = object.__new__(cls)
            self._major = major
            self._minor = minor
            self._patch = patch
            self._prerelease = prerelease
            self._build = build
            self._hash = None
            self._str = None
            return self
        return cls(major, minor, patch, prerelease, build)

    @classmethod
    def _validate_identifiers(
        cls, value: str, pattern: Pattern[str], what: str
    ) -> None:
        """
        Check that a dot-separated identifier string consists only of
        identifiers allowed by the SemVer grammar.

        :param value: the identifier string to check
        :param pattern: the regex a single identifier must match
        :param what: human readable name of the checked part,
            used for the error message
        :raises ValueError: if any dot-separated part is not a valid identifier
        """
        for identifier in value.split("."):
            if not pattern.fullmatch(identifier):
                raise ValueError(
                    f"{value!r} is not a valid {what}. It may only consist of "
                    "dot-separated identifiers, made of alphanumerics and "
                    "hyphens."
                )

    @staticmethod
    def _prerelease_key(identifier: str) -> tuple[int, int, str]:
        if identifier.isascii():
            # For ASCII, isdigit() and isdecimal() agree (only 0-9).
            if not identifier.isdigit():
                return (1, 0, identifier)
        else:
            if not identifier.isdecimal():
                return (1, 0, identifier)
            identifier = "".join(
                str(unicodedata.decimal(character)) for character in identifier
            )

        # Compare decimal values without converting arbitrarily long
        # ASCII identifiers to integers. Keep constructor leading zeros.
        normalized = identifier.lstrip("0") or "0"
        return (0, len(normalized), normalized)

    @classmethod
    def _nat_cmp(cls, a: Optional[str], b: Optional[str]) -> int:
        # Compute identifier keys lazily: most comparisons are decided
        # by the first differing identifier.
        a_parts = (a or "").split(".")
        b_parts = (b or "").split(".")

        for sub_a, sub_b in zip(a_parts, b_parts):
            cmp_result = _cmp(
                cls._prerelease_key(sub_a), cls._prerelease_key(sub_b)
            )
            if cmp_result != 0:
                return cmp_result

        return _cmp(len(a_parts), len(b_parts))

    @property
    def major(self) -> int:
        """The major part of a version (read-only)."""
        return self._major

    @major.setter
    def major(self, value):
        raise AttributeError("attribute 'major' is readonly")

    @property
    def minor(self) -> int:
        """The minor part of a version (read-only)."""
        return self._minor

    @minor.setter
    def minor(self, value):
        raise AttributeError("attribute 'minor' is readonly")

    @property
    def patch(self) -> int:
        """The patch part of a version (read-only)."""
        return self._patch

    @patch.setter
    def patch(self, value):
        raise AttributeError("attribute 'patch' is readonly")

    @property
    def prerelease(self) -> Optional[str]:
        """The prerelease part of a version (read-only)."""
        return self._prerelease

    @prerelease.setter
    def prerelease(self, value):
        raise AttributeError("attribute 'prerelease' is readonly")

    @property
    def build(self) -> Optional[str]:
        """The build part of a version (read-only)."""
        return self._build

    @build.setter
    def build(self, value):
        raise AttributeError("attribute 'build' is readonly")

    def to_tuple(self) -> VersionTuple:
        """
        Convert the Version object to a tuple.

        .. versionadded:: 2.10.0
           Renamed :meth:`Version._astuple` to :meth:`Version.to_tuple` to
           make this function available in the public API.

        :return: a tuple with all the parts

        >>> semver.Version(5, 3, 1).to_tuple()
        (5, 3, 1, None, None)
        """
        return (self._major, self._minor, self._patch, self._prerelease, self._build)

    def to_dict(self) -> VersionDict:
        """
        Convert the Version object to an dict.

        .. versionadded:: 2.10.0
           Renamed :meth:`Version._asdict` to :meth:`Version.to_dict` to
           make this function available in the public API.

        :return: an dict with the keys in the order ``major``, ``minor``,
          ``patch``, ``prerelease``, and ``build``.

        >>> semver.Version(3, 2, 1).to_dict()
        {'major': 3, 'minor': 2, 'patch': 1, 'prerelease': None, 'build': None}
        """
        return {
            "major": self._major,
            "minor": self._minor,
            "patch": self._patch,
            "prerelease": self._prerelease,
            "build": self._build,
        }

    def __iter__(self) -> VersionIterator:
        """Return iter(self)."""
        yield from self.to_tuple()

    @staticmethod
    def _increment_prerelease(string: str) -> str:
        """
        Check if the last part of a dot-separated string is numeric. If yes,
        increase them. Else, add '.0'

        :param string: the prerelease version to increment
        :return: the incremented string
        """
        match = Version._LAST_PRERELEASE.search(string)
        if match:
            next_ = str(int(match.group(2)) + 1)
            string = match.group(1) + next_ if match.group(1) else next_
        else:
            string += ".0"
        return string

    @staticmethod
    def _increment_string(string: str) -> str:
        """
        Look for the last sequence of number(s) in a string and increment.

        :param string: the string to search for.
        :return: the incremented string

        Source:
        http://code.activestate.com/recipes/442460-increment-numbers-in-a-string/#c1
        """
        match = None
        for candidate in Version._LAST_NUMBER.finditer(string):
            match = candidate
        if match:
            next_ = str(int(match.group(1)) + 1)
            start, end = match.span(1)
            string = string[: max(end - len(next_), start)] + next_ + string[end:]
        return string

    def bump_major(self: T) -> T:
        """
        Raise the major part of the version, return a new object but leave self
        untouched.

        :return: new object with the raised major part

        >>> ver = semver.Version.parse("3.4.5")
        >>> ver.bump_major()
        Version(major=4, minor=0, patch=0, prerelease=None, build=None)
        """
        cls = type(self)
        return cls._from_parts(self._major + 1, 0, 0)

    def bump_minor(self: T) -> T:
        """
        Raise the minor part of the version, return a new object but leave self
        untouched.

        :return: new object with the raised minor part

        >>> ver = semver.Version.parse("3.4.5")
        >>> ver.bump_minor()
        Version(major=3, minor=5, patch=0, prerelease=None, build=None)
        """
        cls = type(self)
        return cls._from_parts(self._major, self._minor + 1, 0)

    def bump_patch(self: T) -> T:
        """
        Raise the patch part of the version, return a new object but leave self
        untouched.

        :return: new object with the raised patch part

        >>> ver = semver.Version.parse("3.4.5")
        >>> ver.bump_patch()
        Version(major=3, minor=4, patch=6, prerelease=None, build=None)
        """
        cls = type(self)
        return cls._from_parts(self._major, self._minor, self._patch + 1)

    def bump_prerelease(
        self: T,
        token: Optional[str] = "rc",
        bump_when_empty: Optional[bool] = False
    ) -> T:
        """
        Raise the prerelease part of the version, return a new object but leave
        self untouched.

        .. versionchanged:: 3.1.0
           Parameter `bump_when_empty` added. When set to true, bumps the patch version
           when called with a version that has no prerelease segment, so the return
           value will be considered a newer version.

           Adds `.0` to the prerelease if the last part of the dot-separated
           prerelease is not a number.

        :param token: defaults to ``'rc'``
        :return: new :class:`Version` object with the raised prerelease part.
            The original object is not modified.

        >>> ver = semver.Version.parse("3.4.5")
        >>> ver.bump_prerelease().prerelease
        'rc.1'
        >>> ver.bump_prerelease('').prerelease
        '1'
        >>> ver.bump_prerelease(None).prerelease
        'rc.1'
        >>> str(ver.bump_prerelease(bump_when_empty=True))
        '3.4.6-rc.1'
        """
        cls = type(self)
        patch = self._patch
        if self._prerelease is not None:
            prerelease = cls._increment_prerelease(self._prerelease)
        else:
            if bump_when_empty:
                patch += 1
            if token == "":
                prerelease = "1"
            elif token is None:
                prerelease = "rc.1"
            else:
                token = str(token)
                cls._validate_identifiers(
                    token, cls._PRERELEASE_IDENTIFIER, "prerelease token"
                )
                prerelease = token + ".1"

        return cls._from_parts(self._major, self._minor, patch, prerelease)

    def bump_build(self: T, token: Optional[str] = "build") -> T:
        """
        Raise the build part of the version, return a new object but leave self
        untouched.

        :param token: defaults to ``'build'``
        :return: new :class:`Version` object with the raised build part.
            The original object is not modified.

        >>> ver = semver.Version.parse("3.4.5-rc.1+build.9")
        >>> ver.bump_build()
        Version(major=3, minor=4, patch=5, prerelease='rc.1', \
build='build.10')
        >>> str(semver.Version.parse("3.4.5-rc.1+alpha").bump_build())
        '3.4.5-rc.1+alpha.0'
        """
        cls = type(self)
        if self._build is not None:
            build = self._build
        elif token == "":
            build = "0"
        elif token is None:
            build = "build.0"
        else:
            token = str(token)
            cls._validate_identifiers(token, cls._BUILD_IDENTIFIER, "build token")
            build = token + ".0"

        build = cls._increment_string(build)
        if build == self._build:
            # _increment_string leaves a build without any digits
            # unchanged. Raise it nevertheless by appending ".0",
            # analogous to _increment_prerelease (see :gh:`460`).
            build += ".0"
        return cls._from_parts(
            self._major, self._minor, self._patch, self._prerelease, build
        )

    def compare(self, other: Comparable) -> int:
        """
        Compare self with other.

        :param other: the second version
        :return: The return value is negative if ver1 < ver2,
             zero if ver1 == ver2 and strictly positive if ver1 > ver2

        >>> Version.parse("1.0.0").compare("2.0.0")
        -1
        >>> Version.parse("2.0.0").compare("1.0.0")
        1
        >>> Version.parse("2.0.0").compare("2.0.0")
        0
        """
        cls = type(self)
        if isinstance(other, String.__args__):  # type: ignore
            other = cls.parse(other)
        elif isinstance(other, dict):
            other = cls(**other)
        elif isinstance(other, (tuple, list)):
            other = cls(*other)
        elif not isinstance(other, cls):
            raise TypeError(
                f"Expected str, bytes, dict, tuple, list, or {cls.__name__} instance, "
                f"but got {type(other)}"
            )

        return self._compare_core(other)

    def _compare_core(self, other: "Version") -> int:
        """Compare against an already-constructed Version (no dispatch)."""
        # Slot-direct core comparison: no tuple allocation or slicing.
        if self._major != other._major:
            return -1 if self._major < other._major else 1
        if self._minor != other._minor:
            return -1 if self._minor < other._minor else 1
        if self._patch != other._patch:
            return -1 if self._patch < other._patch else 1

        rc1, rc2 = self._prerelease, other._prerelease
        if rc1 == rc2:
            return 0
        if not rc1:
            return 1 if rc2 else 0
        elif not rc2:
            return -1

        return self._nat_cmp(rc1, rc2)

    def next_version(self: T, part: str, prerelease_token: str = "rc") -> T:
        """
        Determines next version, preserving natural order.

        .. versionadded:: 2.10.0

        .. versionchanged:: 3.1.1

           Drop the build metadata when incrementing an old-style prerelease
           without a dot separator (for example rc3). Previously ``1.2.3-rc3+build.5``
           became ``1.2.3-rc4+build.5`` while ``1.2.3-rc.3+build.5``
           became ``1.2.3-rc.4``.

        This function is taking prereleases into account.
        The "major", "minor", and "patch" raises the respective parts like
        the ``bump_*`` functions. The real difference is using the
        "prerelease" part. It gives you the next patch version of the
        prerelease, for example:

        >>> str(semver.Version.parse("0.1.4").next_version("prerelease"))
        '0.1.5-rc.1'

        Switching to an earlier prerelease token advances the patch version
        so the result remains greater than the original version:

        >>> str(semver.Version.parse("1.2.3-rc.1").next_version("prerelease", "alpha"))
        '1.2.4-alpha.1'

        Old-style counters also advance the patch version if incrementing
        the counter would move backwards under SemVer's lexical ordering:

        >>> str(semver.Version.parse("1.2.3-rc9").next_version("prerelease"))
        '1.2.4-rc10'

        :param part: One of "major", "minor", "patch", or "prerelease"
        :param prerelease_token: prefix string of prerelease, defaults to 'rc'
        :return: new object with the appropriate part raised
        """
        cls = type(self)
        # "build" is currently not used, that's why we use [:-1]
        validparts = cls.NAMES[:-1]
        if part not in validparts:
            raise ValueError(
                f"Invalid part. Expected one of {validparts}, but got {part!r}"
            )
        version = self
        prerelease = version._prerelease
        if prerelease and (
            part == "patch"
            or (part == "minor" and version._patch == 0)
            or (part == "major" and version._minor == version._patch == 0)
        ):
            return version.replace(prerelease=None, build=None)

        # Only check the main parts:
        if part in cls.NAMES[:3]:
            if part == "major":
                return version.bump_major()
            if part == "minor":
                return version.bump_minor()
            return version.bump_patch()
        else:
            if prerelease and prerelease_token:
                prerelease_token = str(prerelease_token)
                cls._validate_identifiers(
                    prerelease_token,
                    cls._PRERELEASE_IDENTIFIER,
                    "prerelease token",
                )
                # Handle old-style prereleases like "rc3" (no dot separator).
                # Plain suffix arithmetic replaces a per-call regex compile:
                # digits increment numerically, so the candidate is greater
                # exactly when the digit count is unchanged (9 -> 10 would
                # sort backwards under lexical identifier comparison).
                if prerelease.startswith(prerelease_token) and (
                    suffix := prerelease[len(prerelease_token) :]
                ).isdigit():
                    num = int(suffix)
                    new_prerelease = f"{prerelease_token}{num + 1}"
                    if len(str(num + 1)) == len(suffix):
                        return version.replace(
                            prerelease=new_prerelease, build=None
                        )
                    return cls._from_parts(
                        version._major,
                        version._minor,
                        version._patch + 1,
                        new_prerelease,
                    )

                if not (
                    prerelease == prerelease_token
                    or prerelease.startswith(prerelease_token + ".")
                ):
                    new_prerelease = f"{prerelease_token}.1"
                    # Greater iff the new first identifier sorts after the
                    # old one (digit handling identical to _prerelease_key).
                    old_first = prerelease.split(".", 1)[0]
                    cand_first = prerelease_token.split(".", 1)[0]
                    first_cmp = _cmp(
                        cls._prerelease_key(cand_first),
                        cls._prerelease_key(old_first),
                    )
                    if first_cmp > 0 or cand_first == old_first:
                        return version.replace(
                            prerelease=new_prerelease, build=None
                        )
                    return version.bump_patch().bump_prerelease(prerelease_token)
            return version.bump_prerelease(prerelease_token, bump_when_empty=True)

    @_comparator
    def __eq__(self, other: Comparable) -> bool:  # type: ignore
        return other is self or self._compare_core(other) == 0  # type: ignore[arg-type]

    @_comparator
    def __ne__(self, other: Comparable) -> bool:  # type: ignore
        return other is not self and self._compare_core(other) != 0  # type: ignore[arg-type]

    @_comparator
    def __lt__(self, other: Comparable) -> bool:
        return self._compare_core(other) < 0  # type: ignore[arg-type]

    @_comparator
    def __le__(self, other: Comparable) -> bool:
        return self._compare_core(other) <= 0  # type: ignore[arg-type]

    @_comparator
    def __gt__(self, other: Comparable) -> bool:
        return self._compare_core(other) > 0  # type: ignore[arg-type]

    @_comparator
    def __ge__(self, other: Comparable) -> bool:
        return self._compare_core(other) >= 0  # type: ignore[arg-type]

    def __getitem__(
        self, index: Union[SupportsIndex, slice]
    ) -> Union[int, Optional[str], Tuple[Union[int, str], ...]]:
        """
        self.__getitem__(index) <==> self[index] Implement getitem.

        If the part  requested is undefined, or a part of the range requested
        is undefined, it will throw an index error.
        Negative indices are not supported.

        :param index: a positive integer indicating the
               offset or a :func:`slice` object
        :raises IndexError: if index is beyond the range or a part is None
        :return: the requested part of the version at position index

        >>> ver = semver.Version.parse("3.4.5")
        >>> ver[0], ver[1], ver[2]
        (3, 4, 5)
        """
        if type(index) is int:
            if index < 0:
                raise IndexError("Version index cannot be negative")
            values = (
                self._major,
                self._minor,
                self._patch,
                self._prerelease,
                self._build,
            )
            if index >= 5 or values[index] is None:
                raise IndexError("Version part undefined")
            return values[index]
        if isinstance(index, slice):
            start = None if index.start is None else operator.index(index.start)
            stop = None if index.stop is None else operator.index(index.stop)
            index = slice(start, stop, index.step)
        else:
            start = operator.index(index)
            stop = start + 1
            index = slice(start, stop)

        if (start is not None and start < 0) or (stop is not None and stop < 0):
            raise IndexError("Version index cannot be negative")

        part = tuple(cast(Iterable, self.to_tuple()[index]))

        if not part or any(p is None for p in part):
            raise IndexError("Version part undefined")
        if len(part) == 1:
            return part[0]
        return part

    def __repr__(self) -> str:
        s = ", ".join("%s=%r" % (key, val) for key, val in self.to_dict().items())
        return "%s(%s)" % (type(self).__name__, s)

    def __str__(self) -> str:
        # getattr default also covers instances unpickled from pickles
        # created before the cache slots existed.
        cached = getattr(self, "_str", None)
        if cached is not None:
            return cached
        version = "%d.%d.%d" % (self.major, self.minor, self.patch)
        if self.prerelease:
            version += "-%s" % self.prerelease
        if self.build:
            version += "+%s" % self.build
        self._str = version
        return version

    def __hash__(self) -> int:
        """
        Compute a hash value for the version.

        Versions that compare equal will have the same hash value.

        :return: the hash value of the version

        .. versionchanged:: 3.1.3

           Equal numeric prerelease identifiers (e.g. "007" and "7")
           now hash equally, fixing set and dict behavior.
        """
        cached = getattr(self, "_hash", None)
        if cached is not None:
            return cached
        # Normalize the prerelease with the same key used for comparison so
        # that versions comparing equal (e.g. "007" and "7") hash equal.
        prerelease = (
            tuple(self._prerelease_key(x) for x in self.prerelease.split("."))
            if self.prerelease
            else ()
        )
        result = hash((self.major, self.minor, self.patch, prerelease))
        self._hash = result
        return result

    def __getstate__(self) -> tuple[dict[str, Any] | None, dict[str, Any]]:
        # Defining __getstate__/__setstate__ makes pickle protocols 0-1
        # work (copyreg refuses __slots__ classes without them). The state
        # shape matches the default protocol>=2 shape, minus the lazy
        # caches, so older pickles keep loading unchanged.
        slot_state: dict[str, Any] = {}
        for klass in type(self).__mro__:
            names = getattr(klass, "__slots__", ()) or ()
            if isinstance(names, str):
                names = (names,)
            for name in names:
                if name in ("_hash", "_str", "__dict__", "__weakref__"):
                    continue
                if hasattr(self, name):
                    slot_state[name] = getattr(self, name)
        return (getattr(self, "__dict__", None) or None, slot_state)

    def __setstate__(self, state: tuple[dict[str, Any] | None, dict[str, Any]]):
        dict_state, slot_state = state
        if dict_state:
            self.__dict__.update(dict_state)
        for name, value in slot_state.items():
            setattr(self, name, value)
        self._hash = None
        self._str = None

    def __copy__(self) -> "Version":
        # Version is immutable, so an exact Version copies to itself.
        # Subclasses may add mutable state; copy their full state.
        if type(self) is Version:
            return self
        cls = type(self)
        new = object.__new__(cls)
        dict_state, slot_state = self.__getstate__()
        new.__setstate__(
            (dict(dict_state) if dict_state else None, dict(slot_state))
        )
        return new

    def __deepcopy__(self, memo: dict[int, Any]) -> "Version":
        if type(self) is Version:
            return self
        from copy import deepcopy

        cls = type(self)
        new = object.__new__(cls)
        memo[id(self)] = new
        dict_state, slot_state = self.__getstate__()
        new.__setstate__(
            (deepcopy(dict_state, memo), deepcopy(slot_state, memo))
        )
        return new

    def finalize_version(self: T) -> T:
        """
        Remove any prerelease and build metadata from the version.

        :return: a new instance with the finalized version string

        >>> str(semver.Version.parse('1.2.3-rc.5').finalize_version())
        '1.2.3'
        """
        cls = type(self)
        return cls._from_parts(self._major, self._minor, self._patch)

    def match(self, match_expr: str) -> bool:
        """
        Compare self to match a match expression.

        :param match_expr: optional operator and version; valid operators are
              ``<``   smaller than
              ``>``   greater than
              ``>=``  greator or equal than
              ``<=``  smaller or equal than
              ``==``  equal
              ``!=``  not equal
        :return: True if the expression matches the version, otherwise False

        >>> semver.Version.parse("2.0.0").match(">=1.0.0")
        True
        >>> semver.Version.parse("1.0.0").match(">1.0.0")
        False
        >>> semver.Version.parse("4.0.4").match("4.0.4")
        True
        """
        prefix = match_expr[:2]
        if prefix in (">=", "<=", "==", "!="):
            match_version = match_expr[2:]
        elif prefix and prefix[0] in (">", "<"):
            prefix = prefix[0]
            match_version = match_expr[1:]
        elif match_expr and match_expr[0] in "0123456789":
            prefix = "=="
            match_version = match_expr
        else:
            raise ValueError(
                "match_expr parameter should be in format <op><ver>, "
                "where <op> is one of "
                "['<', '>', '==', '<=', '>=', '!=']. "
                "You provided: %r" % match_expr
            )

        possibilities = _MATCH_POSSIBILITIES[prefix]
        cmp_res = self._compare_core(type(self).parse(match_version))

        return cmp_res in possibilities

    @classmethod
    def parse(
        cls: Type[T], version: String, optional_minor_and_patch: bool = False
    ) -> T:
        """
        Parse version string to a Version instance.

        .. versionchanged:: 2.11.0
           Changed method from static to classmethod to
           allow subclasses.
        .. versionchanged:: 3.0.0
           Added optional parameter ``optional_minor_and_patch`` to allow
           optional minor and patch parts.
        .. versionchanged:: 3.1.0
           Rejected non-ASCII digits and trailing newlines in version strings.
        .. versionchanged:: 3.1.3
           Rejected version strings longer than :attr:`MAX_LENGTH`.

        :param version: version string, at most :attr:`MAX_LENGTH` characters
        :param optional_minor_and_patch: if set to true, the version string to parse \
           can contain optional minor and patch parts. Optional parts are set to zero.
           By default (False), the version string to parse has to follow the semver
           specification.
        :return: a new :class:`Version` instance
        :raises ValueError: if version is invalid or exceeds :attr:`MAX_LENGTH`
        :raises TypeError: if version contains the wrong type

        >>> semver.Version.parse('3.4.5-pre.2+build.4')
        Version(major=3, minor=4, patch=5, \
prerelease='pre.2', build='build.4')
        """
        if isinstance(version, bytes):
            version = version.decode("UTF-8")
        elif not isinstance(version, String.__args__):  # type: ignore
            raise TypeError("not expecting type '%s'" % type(version))

        if len(version) > cls.MAX_LENGTH:
            raise ValueError(
                f"Version string exceeds maximum length of {cls.MAX_LENGTH} characters"
            )

        if _native_parse_parts is not None and not optional_minor_and_patch:  # pragma: no cover
            try:
                return cls(*_native_parse_parts(version))
            except ValueError:
                # The backend uses bounded Rust integers. Falling through keeps
                # Python's arbitrary-size integer and exact error contracts.
                pass

        if optional_minor_and_patch:
            pattern = cls._REGEX_OPTIONAL_MINOR_AND_PATCH
        else:
            pattern = cls._REGEX
        match = pattern.match(version)
        if match is None:
            raise ValueError(f"{version} is not valid SemVer string")

        # Positional groups + int() here keep parse() on the __init__
        # fast path; the regex has already validated the digit strings.
        # Indexed groups are only safe for the default patterns (indices
        # follow _REGEX_TEMPLATE); overridden patterns keep named groups.
        if pattern is Version._REGEX or (
            pattern is Version._REGEX_OPTIONAL_MINOR_AND_PATCH
        ):
            major, minor, patch, prerelease, build = match.group(1, 2, 3, 4, 5)
        else:
            major, minor, patch, prerelease, build = match.group(
                "major", "minor", "patch", "prerelease", "build"
            )
        return cls._from_parts(
            int(major),
            int(minor) if minor else 0,
            int(patch) if patch else 0,
            prerelease,
            build,
        )

    def replace(self: T, **parts: Union[int, Optional[str]]) -> T:
        """
        Replace one or more parts of a version and return a new :class:`Version`
        object, but leave self untouched.

        .. versionadded:: 2.9.0
           Added :func:`Version.replace`

        :param parts: the parts to be updated. Valid keys are:
          ``major``, ``minor``, ``patch``, ``prerelease``, or ``build``
        :return: the new :class:`~semver.version.Version` object with
          the changed parts
        :raises TypeError: if ``parts`` contain invalid keys
        """
        cls = type(self)
        # Fixed part names (to_dict keys), independent of cls.NAMES.
        unknownkeys = set(parts) - {"major", "minor", "patch", "prerelease", "build"}
        if unknownkeys:
            raise TypeError(
                "replace() got %d unexpected keyword argument(s): %s"
                % (len(unknownkeys), ", ".join(unknownkeys))
            )
        major = parts.get("major", self._major)
        minor = parts.get("minor", self._minor)
        patch = parts.get("patch", self._patch)
        prerelease = parts.get("prerelease", self._prerelease)
        build = parts.get("build", self._build)
        if (
            type(major) is int
            and type(minor) is int
            and type(patch) is int
            and (prerelease is None or type(prerelease) is str)
            and (build is None or type(build) is str)
        ):
            return cls._from_parts(major, minor, patch, prerelease, build)  # type: ignore[arg-type]
        return cls(major, minor, patch, prerelease, build)  # type: ignore[arg-type]

    @classmethod
    def is_valid(cls, version: String) -> bool:
        """
        Check if the string is a valid semver version.

        .. versionadded:: 2.9.1

        .. versionchanged:: 3.0.0
           Renamed from :meth:`~semver.version.Version.isvalid`

        :param version: the version string to check, as str or UTF-8 encoded bytes
        :return: True if the version string is a valid semver version, False
                 otherwise.
        """
        # Regex-only check avoids constructing a throwaway Version.
        # Fall back to parse() when a subclass overrides it (its grammar
        # may differ) or when the optional native backend is active.
        parse_overridden = getattr(cls.parse, "__func__", None) is not getattr(
            Version.parse, "__func__", None
        )
        if _native_parse_parts is not None or parse_overridden:
            try:
                cls.parse(version)
                return True
            except ValueError:
                return False
        if isinstance(version, bytes):
            try:
                version = version.decode("UTF-8")
            except UnicodeDecodeError:
                return False
        elif not isinstance(version, str):
            raise TypeError("not expecting type '%s'" % type(version))
        if len(version) > cls.MAX_LENGTH:
            return False
        return cls._REGEX.match(version) is not None

    def is_compatible(self, other: "Version") -> bool:
        """
        Check if current version is compatible with other version.

        Major-zero versions must have the same precedence. For a nonzero
        major version, the major parts must match and the other minor part
        must be at least as high. Prereleases are compared by precedence.
        Build metadata is ignored, and patch versions matter only for major
        zero.

        .. versionadded:: 3.0.0

        .. versionchanged:: 3.2.1

           Uses the same prerelease precedence rules as version comparison.

        :param other: the version to check for compatibility
        :return: True, if ``other`` is compatible with the old version,
                 otherwise False

        >>> Version(1, 1, 0).is_compatible(Version(1, 0, 0))
        False
        >>> Version(1, 0, 0).is_compatible(Version(1, 1, 0))
        True
        """
        if not isinstance(other, Version):
            raise TypeError(f"Expected a Version type but got {type(other)}")

        if self.major != other.major or self.minor > other.minor:
            return False

        # All major-0 versions should be incompatible with anything but itself
        if self.major == 0 and (self.minor != other.minor or self.patch != other.patch):
            return False

        return (
            self.prerelease == other.prerelease
            or self._nat_cmp(self.prerelease, other.prerelease) == 0
        )


#: Keep the VersionInfo name for compatibility
VersionInfo = Version
