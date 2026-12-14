from semver import Version


def test_version_updates_preserve_subclass() -> None:
    class TaggedVersion(Version):
        pass

    version = TaggedVersion.parse("1.2.3-rc.1+build.2")
    updates: tuple[TaggedVersion, ...] = (
        version.bump_major(),
        version.bump_minor(),
        version.bump_patch(),
        version.bump_prerelease(),
        version.bump_build(),
        version.next_version("prerelease"),
        version.finalize_version(),
        version.replace(minor=4),
    )
    assert all(type(updated) is TaggedVersion for updated in updates)
