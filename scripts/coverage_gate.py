# SPDX-FileCopyrightText: 2026 Randy Northrup
# SPDX-License-Identifier: MIT
"""How much of hub/ the tests run, on all systems together, and whether that is enough.

  python scripts/coverage_gate.py FOLDER      FOLDER holds the .coverage.* files the test jobs made

Each system runs only its own part (macos.py, linux.py, the Keychain, DPAPI), so one system's number says little.
Fails below STATEMENTS or BRANCHES percent: raise them when the tests get better, never lower them.
"""
import glob
import json
import os
import subprocess
import sys

STATEMENTS, BRANCHES = 90, 80


def percent(done, all_of_it):
    return 100.0 * done / all_of_it if all_of_it else 100.0


def verdict(totals):
    """(the lines to show, whether both are enough) for coverage's own totals."""
    found = (("Statements", percent(totals["covered_lines"], totals["num_statements"]), STATEMENTS),
             ("Branches", percent(totals["covered_branches"], totals["num_branches"]), BRANCHES))
    return ["%s: %.1f%% (at least %d%%)" % row for row in found], all(got >= least for _, got, least in found)


def main(folder):
    files = glob.glob(os.path.join(folder, "**", ".coverage*"), recursive=True)
    if not files:
        sys.exit("no coverage files in %s" % folder)
    coverage = [sys.executable, "-m", "coverage"]
    subprocess.run([*coverage, "combine", "--keep", *files], check=True, stdout=subprocess.DEVNULL)
    subprocess.run([*coverage, "report", "--show-missing", "--skip-covered"], check=True)
    subprocess.run([*coverage, "json", "-q", "-o", "coverage.json"], check=True)
    with open("coverage.json", encoding="utf-8") as f:
        lines, enough = verdict(json.load(f)["totals"])
    print("\n".join(["", *lines]))
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write("### Test coverage of hub/, all systems together\n\n" + "\n".join("- " + line for line in lines) + "\n")
    return 0 if enough else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]) if len(sys.argv) == 2 else __doc__)
