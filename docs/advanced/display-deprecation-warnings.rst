.. _sec_display_deprecation_warnings:

Displaying Deprecation Warnings
===============================

.. meta::
   :description lang=en:
      Displaying and filtering deprecation warnings

By default, Python `ignores deprecation warnings <https://docs.python.org/3/library/warnings.html#default-warning-filter>`_
unless they are triggered directly by code in ``__main__``.
semver's own warnings follow the same rule: a script that calls a deprecated
semver function directly shows the warning, but calls made from an imported
module, such as your application or library code, stay silent.
``semver.compare`` issues a :exc:`PendingDeprecationWarning`, which Python
ignores by default even in ``__main__``.

To see all deprecation warnings, turn them on with one of
the following methods:

* Use the option `-Wd <https://docs.python.org/3/using/cmdline.html#cmdoption-w>`_
  to enable default warnings:

  * Directly running the Python command::

       $ python3 -Wd scriptname.py

  * Add the option in the shebang line (something like ``#!/usr/bin/python3``)
    after the command::

       #!/usr/bin/python3 -Wd

* In your own scripts add a filter to ensure that *all* warnings are displayed:

   .. code-block:: python

       import warnings
       warnings.simplefilter("default")
       # Call your semver code

   For further details, see the section
   `Overriding the default filter <https://docs.python.org/3/library/warnings.html#overriding-the-default-filter>`_
   of the Python documentation.
