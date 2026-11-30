"""Repeatable micro-benchmarks for the 10x betterment loop.

Usage: .venv\\Scripts\\python.exe bench_10x.py [label]
Prints us/op (best of 5 repeats) so runs are comparable across passes.
"""
import sys
import timeit

sys.path.insert(0, "src")
from semver import Version  # noqa: E402

V1 = Version.parse("1.2.3-rc.1+build.5")
V2 = Version.parse("1.2.4")
POOL = [Version.parse(f"{i % 5}.{i % 7}.{i}-rc.{i % 3}") for i in range(50)]

CASES = [
    ("construct", "Version(1, 2, 3)", 20000),
    ("parse_simple", "Version.parse('10.20.30')", 20000),
    ("parse_full", "Version.parse('1.2.3-alpha.beta.11+build.42-x')", 20000),
    ("parse_bytes", "Version.parse(b'1.2.3-rc.1')", 20000),
    ("compare_lt", "V1 < V2", 50000),
    ("compare_eq", "V1 == V1", 50000),
    ("compare_str", "V1.compare('1.2.4')", 20000),
    ("sort50", "sorted(POOL)", 2000),
    ("hash_set", "hash(V1)", 50000),
    ("str", "str(V1)", 50000),
    ("bump_patch", "V2.bump_patch()", 20000),
    ("bump_prerelease", "V1.bump_prerelease()", 20000),
    ("match", "V2.match('>=1.0.0')", 20000),
    ("is_valid", "Version.is_valid('1.2.3-rc.1+b.2')", 20000),
    ("next_version", "V1.next_version('prerelease')", 10000),
    ("replace", "V1.replace(patch=9)", 20000),
    ("to_tuple", "V1.to_tuple()", 50000),
    ("getitem", "V1[2]", 50000),
    ("repr", "repr(V1)", 20000),
]

def main() -> None:
    label = sys.argv[1] if len(sys.argv) > 1 else "run"
    g = {"Version": Version, "V1": V1, "V2": V2, "POOL": POOL}
    print(f"== {label} ==")
    total = 0.0
    for name, stmt, number in CASES:
        best = min(timeit.repeat(stmt, globals=g, number=number, repeat=5))
        us = best / number * 1e6
        total += us
        print(f"{name:<18} {us:9.3f} us/op")
    print(f"{'TOTAL':<18} {total:9.3f} us/op")

if __name__ == "__main__":
    main()
