"""python -m astrocal: the event calendar's command line (astrocal.calendar.cli)."""
import sys

from .calendar.cli import main

if __name__ == "__main__":
    sys.exit(main())
