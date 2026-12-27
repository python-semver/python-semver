"""Typing for semver."""

from collections.abc import Callable, Iterator
from typing import Dict, Optional, Tuple, TypeVar, Union

VersionPart = Union[int, Optional[str]]
VersionTuple = Tuple[int, int, int, Optional[str], Optional[str]]
VersionDict = Dict[str, VersionPart]
VersionIterator = Iterator[VersionPart]
String = Union[str, bytes, bytearray, memoryview]
F = TypeVar("F", bound=Callable)
