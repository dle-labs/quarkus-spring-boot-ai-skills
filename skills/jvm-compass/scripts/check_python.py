#!/usr/bin/env python3
"""
Checks that this Python can run the code map scripts (Python 3.8 or newer).

Exit code 0 and "OK ..." when it can; exit code 1 and an explanation when it cannot.
Written so that even very old Pythons (2.7, 3.0-3.7) can run it and print the explanation.

Usage: python3 check_python.py
"""
import sys

MIN = (3, 8)


def main():
    v = sys.version_info
    found = "%d.%d.%d" % (v[0], v[1], v[2])
    if tuple(v[:2]) >= MIN:
        sys.stdout.write("OK: Python %s (%s)\n" % (found, sys.executable))
        return 0
    sys.stderr.write(
        "ERROR: the code map needs Python %d.%d or newer, but this is Python %s (%s).\n"
        "Fix it in one of these ways, then run the skill again:\n"
        "  - with mise:  mise install   (run it in the skill folder; it reads mise.toml there)\n"
        "  - or install Python %d.%d+ from https://www.python.org/downloads/ or your package manager\n"
        % (MIN[0], MIN[1], found, sys.executable, MIN[0], MIN[1]))
    return 1


if __name__ == "__main__":
    sys.exit(main())
