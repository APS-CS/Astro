r"""Start AstroNatal. Start.bat runs, from the delivered folder:

    python\python.exe -I -B -m astrocal.natal_app --data data
"""
import sys

from .natal.app import main

if __name__ == "__main__":
    sys.exit(main())
