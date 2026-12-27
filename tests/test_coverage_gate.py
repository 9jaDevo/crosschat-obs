# SPDX-FileCopyrightText: 2026 Randy Northrup
# SPDX-License-Identifier: MIT
"""scripts/coverage_gate.py: what counts as enough, for statements and branches each on its own."""
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))

import coverage_gate  # noqa: E402


@pytest.mark.parametrize("lines, branches, enough", [(900, 80, True), (899, 80, False), (900, 79, False), (1000, 100, True)])
def test_both_numbers_have_to_be_enough(lines, branches, enough):
    said, passed = coverage_gate.verdict({"covered_lines": lines, "num_statements": 1000, "covered_branches": branches, "num_branches": 100})
    assert passed is enough and said[0].startswith("Statements: %.1f%%" % (lines / 10))


def test_no_data_is_a_failure(tmp_path):
    with pytest.raises(SystemExit) as told:
        coverage_gate.main(str(tmp_path))
    assert "no coverage files" in str(told.value)
