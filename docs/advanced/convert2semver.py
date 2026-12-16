import packaging.version

import semver


def convert2semver(ver: packaging.version.Version) -> semver.Version:
    """Converts a PyPI version into a semver version

    :param ver: the PyPI version
    :return: a semver version
    :raises ValueError: if epoch, post, or local parts or more than
        three release parts are used
    """
    if ver.epoch:
        raise ValueError("Can't convert an epoch to semver")
    if ver.post is not None:
        raise ValueError("Can't convert a post part to semver")
    if ver.local is not None:
        raise ValueError("Can't convert a local version label to semver")
    if len(ver.release) > 3:
        raise ValueError("Can't convert more than three release parts to semver")

    pre = None if ver.pre is None else ".".join([str(i) for i in ver.pre])
    build = None if ver.dev is None else f"dev{ver.dev}"
    return semver.Version(*ver.release, prerelease=pre, build=build)
