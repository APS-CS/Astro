"""Start-up: self-tests, place index, server, browser (natal specification,
sections 12 and 15). The console shows only status lines, never user data.
"""
from __future__ import annotations

import argparse
import os
import webbrowser
from typing import List, Optional

from ..core.datafiles import DataFileError
from ..core.ephemeris import pyswisseph_version
from . import APP_NAME, APP_VERSION, api, places, selftest, server


def say(text: str) -> None:
    print(text, flush=True)


def main(argv: Optional[List[str]] = None) -> int:
    p = argparse.ArgumentParser(prog="astrocal.natal_app", description=f"Start {APP_NAME}.")
    p.add_argument("--data", required=True, help="the app's data folder")
    p.add_argument("--no-browser", action="store_true",
                   help="print the address instead of opening the browser (for testing)")
    args = p.parse_args(argv)
    try:
        return _start(args)
    except KeyboardInterrupt:  # Ctrl+C in the window: a normal way to stop, not a failure
        say(f"{APP_NAME} has stopped.")
        return 0


def _start(args) -> int:
    say(f"{APP_NAME} {APP_VERSION} is starting...")
    report = selftest.run(args.data)
    for rel in report.missing_optional:
        say(f"Note: asteroid file missing: {rel}")
    if not report.ok:
        say(f"{APP_NAME} cannot start, because a self-test failed:")
        for problem in report.problems:
            say(f"  {problem}")
        return 1
    try:
        index = places.load(os.path.join(args.data, selftest.GEONAMES_FOLDER), report.checksums)
    except DataFileError as exc:
        say(f"{APP_NAME} cannot start: {exc}")
        return 1

    provenance = api.Provenance(APP_VERSION, pyswisseph_version(), report.checksums,
                                report.checksum_list_sha256)
    try:
        srv = server.create(index, provenance,
                            {"APP_VERSION": APP_VERSION, "PYSWISSEPH_VERSION": provenance.pyswisseph_version},
                            log=say)
    except OSError as exc:
        say(f"{APP_NAME} cannot start: the local server could not be opened ({exc.strerror or exc}).")
        return 1
    if args.no_browser:
        say(srv.url)
    else:
        webbrowser.open(srv.url)
    say(f"{APP_NAME} is running. Close this window to quit.")
    srv.run()  # Ctrl+C here ends in main; run() closes the server on the way out
    say(f"{APP_NAME} has stopped.")
    return 0
