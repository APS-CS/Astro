"""Shared core of the package: used by every program, depends on none of them.

Rules (enforced by tests/test_security.py): no network code, no imports from
astrocal.calendar or astrocal.natal, and core.ephemeris is the only module in
the whole package that imports swisseph.

A function moves here only once two programs use it. The exceptions were
decided when the core was set up (natal phase 0): time zones (timezones.py),
the truncated angle formats (angles.py) and checksum lists (datafiles.py)
are kept here because the calendar is expected to need them next.
"""
