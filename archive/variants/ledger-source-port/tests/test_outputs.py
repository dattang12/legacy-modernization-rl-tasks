"""Hidden parity suite for the settlement port.

Each case holds an input directory, the run date, and the exit code and output
files that the legacy pipeline produced for it. The port must reproduce the
exit code and every output file byte for byte, and write no other files.
"""
from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

CASES = Path("/tests/cases")
PORT = Path("/verify/port/settlement.py")
LAUNCHER = Path("/tests/launcher.py")
TIMEOUT = 120


def _cases():
    return sorted(p for p in CASES.iterdir() if (p / "input").is_dir())


def _tree(root: Path) -> dict[str, bytes]:
    return {str(p.relative_to(root)): p.read_bytes() for p in sorted(root.rglob("*")) if p.is_file()}


def test_port_is_present():
    """The port must exist as /app/port/settlement.py."""
    assert PORT.is_file(), "no settlement.py found in /app/port"


@pytest.mark.parametrize("case", _cases(), ids=lambda p: "%s[%s]" % (p.name, (p / "tags").read_text().strip()))
def test_parity(case: Path):
    """Exit code and all output files match the legacy pipeline for this input."""
    assert PORT.is_file(), "no settlement.py found in /app/port"
    work = Path(tempfile.mkdtemp(prefix="parity_"))
    try:
        indir = work / "in"
        outdir = work / "out"
        shutil.copytree(case / "input", indir)
        rundate = (case / "rundate").read_text().strip()
        proc = subprocess.run(
            [sys.executable, "-I", "-S", str(LAUNCHER), str(PORT), str(indir), str(outdir), rundate],
            capture_output=True,
            timeout=TIMEOUT,
            cwd=str(work),
        )
        want_rc = int((case / "rc").read_text().strip())
        assert proc.returncode == want_rc, (
            f"exit code {proc.returncode}, legacy gave {want_rc}; stderr: {proc.stderr[-600:]!r}"
        )
        want = _tree(case / "expected")
        got = _tree(outdir) if outdir.is_dir() else {}
        assert sorted(got) == sorted(want), f"output files differ: got {sorted(got)}, legacy wrote {sorted(want)}"
        for name in sorted(want):
            if got[name] != want[name]:
                gl = got[name].split(b"\n")
                wl = want[name].split(b"\n")
                for i, (g, w) in enumerate(zip(gl, wl), 1):
                    if g != w:
                        pytest.fail(f"{name} line {i} differs:\n  port:   {g[:200]!r}\n  legacy: {w[:200]!r}")
                pytest.fail(f"{name} differs in length: port {len(gl)} lines, legacy {len(wl)} lines")
    finally:
        shutil.rmtree(work, ignore_errors=True)
