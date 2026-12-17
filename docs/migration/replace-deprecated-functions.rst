.. _sec_replace_deprecated_functions:

Replacing Deprecated Functions
==============================

.. meta::
   :description lang=en:
      Replacing deprecated functions

.. versionchanged:: 2.10.0
   The development team of semver has decided to deprecate certain functions on
   the module level. The preferred way of using semver is through the
   :class:`~semver.version.Version` class.

The deprecated functions can still be used in version 2.10.0 and above.
However, in future versions of semver, the deprecated functions will be removed.


Deprecated Module Level Functions
---------------------------------

The following list shows the deprecated module level functions and how you can replace
them with code which is compatible for future versions:

* :func:`semver.bump_major <semver._deprecated.bump_major>`,
  :func:`semver.bump_minor <semver._deprecated.bump_minor>`,
  :func:`semver.bump_patch <semver._deprecated.bump_patch>`,
  :func:`semver.bump_prerelease <semver._deprecated.bump_prerelease>`,
  :func:`semver.bump_build <semver._deprecated.bump_build>`

  Replace them with the respective methods of the :class:`~semver.version.Version`
  class.
  For example, the function :func:`semver.bump_major <semver._deprecated.bump_major>` is replaced by
  :meth:`Version.bump_major <semver.version.Version.bump_major>` and calling the ``str(versionobject)``:

  .. code-block:: python

     >>> s1 = semver.bump_major("3.4.5")
     >>> s2 = str(Version.parse("3.4.5").bump_major())
     >>> s1 == s2
     True

  Likewise with the other module level functions.

* :func:`semver.finalize_version <semver._deprecated.finalize_version>`

  Replace it with :meth:`Version.finalize_version <semver.version.Version.finalize_version>`:

  .. code-block:: python

     >>> s1 = semver.finalize_version('1.2.3-rc.5')
     >>> s2 = str(semver.Version.parse('1.2.3-rc.5').finalize_version())
     >>> s1 == s2
     True

* :func:`semver.format_version <semver._deprecated.format_version>`

  Replace it with ``str(versionobject)``:

  .. code-block:: python

     >>> s1 = semver.format_version(5, 4, 3, 'pre.2', 'build.1')
     >>> s2 = str(Version(5, 4, 3, 'pre.2', 'build.1'))
     >>> s1 == s2
     True

* :func:`semver.max_ver <semver._deprecated.max_ver>`

  For version strings, use ``max(..., key=Version.parse)``. The key compares the
  inputs in version order, and :func:`max` returns the selected input string.

  .. code-block:: python

     >>> max("1.2.9", "1.2.10", key=Version.parse)
     '1.2.10'

  If the selected input could be UTF-8 encoded bytes, parse the inputs
  first to keep the string result of ``max_ver``:

  .. code-block:: python

     >>> str(max(map(Version.parse, ["1.2.9", b"1.2.10"])))
     '1.2.10'

* :func:`semver.min_ver <semver._deprecated.min_ver>`

  For version strings, use ``min(..., key=Version.parse)`` to return the
  smallest input string in version order.

  .. code-block:: python

     >>> min("1.2.9", "1.2.10", key=Version.parse)
     '1.2.9'

  If the selected input could be UTF-8 encoded bytes, parse the inputs
  first to keep the string result of ``min_ver``:

  .. code-block:: python

     >>> str(min(map(Version.parse, ["1.2.10", b"1.2.9"])))
     '1.2.9'

* :func:`semver.parse <semver._deprecated.parse>`

  Replace it with :meth:`Version.parse <semver.version.Version.parse>` and call
  :meth:`Version.to_dict <semver.version.Version.to_dict>`:

  .. code-block:: python

     >>> v1 = semver.parse("1.2.3")
     >>> v2 = Version.parse("1.2.3").to_dict()
     >>> v1 == v2
     True

* :func:`semver.parse_version_info <semver._deprecated.parse_version_info>`

  Replace it with :meth:`Version.parse <semver.version.Version.parse>`:

  .. code-block:: python

     >>> v1 = semver.parse_version_info("3.4.5")
     >>> v2 = Version.parse("3.4.5")
     >>> v1 == v2
     True

* :func:`semver.replace <semver._deprecated.replace>`

  Replace it with :meth:`Version.replace <semver.version.Version.replace>`:

  .. code-block:: python

     >>> s1 = semver.replace("1.2.3", major=2, patch=10)
     >>> s2 = str(Version.parse('1.2.3').replace(major=2, patch=10))
     >>> s1 == s2
     True


Deprected Version methods
-------------------------

The following list shows the deprecated methods of the :class:`~semver.version.Version` class.

* :meth:`Version.isvalid <semver.version.Version.isvalid>`

   Replace it with :meth:`Version.is_valid <semver.version.Version.is_valid>`:


Deprecated Classes
------------------

* :class:`VersionInfo <semver.version.VersionInfo>`

   The class was renamed to :class:`~semver.version.Version`.
   Don't use the old name anymore.
