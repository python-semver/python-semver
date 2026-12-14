Checking for a Compatible Semver Version
========================================

.. meta::
   :description lang=en:
      Check for a compatible semver version

To check if a *change* from a semver version ``a`` to a semver
version ``b`` is *compatible* according to semver rule, use the method
:meth:`~semver.version.Version.is_compatible`.

The expression ``a.is_compatible(b) is True`` if one of the following
statements is true:

* Both versions have the same precedence, including for major zero.
* Both versions have the same nonzero major, the minor version of ``b``
  is at least that of ``a``, and their prereleases have equal precedence
  or are both absent.

In all other cases, the result is false.

Build metadata is ignored. Patch versions matter only for major zero.


* Two different majors:

  .. code-block:: python

      >>> a = Version(1, 1, 1)
      >>> b = Version(2, 0, 0)
      >>> a.is_compatible(b)
      False
      >>> b.is_compatible(a)
      False

* Two different minors:

  .. code-block:: python

      >>> a = Version(1, 1, 0) 
      >>> b = Version(1, 0, 0)
      >>> a.is_compatible(b)
      False
      >>> b.is_compatible(a)
      True

* The same two majors and minors:

  .. code-block:: python

      >>> a = Version(1, 1, 1) 
      >>> b = Version(1, 1, 0) 
      >>> a.is_compatible(b)
      True
      >>> b.is_compatible(a)
      True

* Release and pre-release:

  .. code-block:: python

      >>> a = Version(1, 1, 1)
      >>> b = Version(1, 0, 0,'rc1')
      >>> a.is_compatible(b)
      False
      >>> b.is_compatible(a)
      False

* Different pre-releases:

  .. code-block:: python

      >>> a = Version(1, 0, 0, 'rc1')
      >>> b = Version(1, 0, 0, 'rc2')
      >>> a.is_compatible(b)
      False
      >>> b.is_compatible(a)
      False

* Prereleases with equal precedence:

  .. code-block:: python

      >>> a = Version(1, 0, 0,'rc1')
      >>> b = Version(1, 0, 0,'rc1')
      >>> a.is_compatible(b)
      True
      >>> Version(1, 2, 3, prerelease="rc.07").is_compatible(
      ...     Version(1, 3, 0, prerelease="rc.7")
      ... )
      True

* All major zero versions are incompatible with anything but itself:

  .. code-block:: python

      >>> Version(0, 1, 0).is_compatible(Version(0, 1, 1))
      False

      # Only identical versions are compatible for major zero versions:
      >>> Version(0, 1, 0).is_compatible(Version(0, 1, 0))
      True
