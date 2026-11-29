"""The bundled standalone self-check must run green on a bare interpreter."""
from __future__ import annotations

import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, "examples", "minimal_selfcheck.py")


def test_minimal_selfcheck_passes_on_its_own():
    """It imports nothing from doc.structure, so this also proves the four rules
    are re-stated independently rather than only asserted against themselves."""
    result = subprocess.run([sys.executable, SCRIPT], cwd=ROOT, capture_output=True,
                            text=True, encoding="utf-8")
    assert result.returncode == 0, result.stderr
    for tag in ("AC1", "AC2", "AC3", "AC4"):
        assert tag in result.stdout
    assert "all self-checks PASS" in result.stdout


def test_minimal_selfcheck_does_not_import_the_module():
    with open(SCRIPT, encoding="utf-8") as fh:
        source = fh.read()
    assert "doc.structure" not in source.replace("doc.structure, so", "")
