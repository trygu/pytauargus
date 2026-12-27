"""MOD MinFreq count-bounds trick for two non-singleton unsafe cells.

Upstream tauhitas commit 2e56e48 (issue #307) adds the missing
``else DoIt = true;`` branch in SetCountBounds. With ``MINFREQ=1`` a row
with exactly two frequency-unsafe cells whose contributor counts are both
above one (no singletons), and whose combined count still fails the
minimum-records rule, must get the pseudo-cell constraint that protects
their sum.

The table uses ``FREQ(5,10)`` (hitas MINCOUNT = 4):

  row R1: C1 (freq 2), C2 (freq 2), C3 (freq 10)
  row R2: C1 (freq 10), C2 (freq 10), C3 (freq 10)

C1 and C2 are the two non-singleton frequency-unsafe cells; their row has
4 contributors, so the sum C1 + C2 must be protected. While C3 is
published, C1 + C2 equals the published R1 total (120) minus C3 (100),
so C3 must be suppressed. Without the count-bounds trick (``MinFreq=0``)
C3 stays visible and only the usual secondary cells are suppressed.
"""

import os
import subprocess
import sys
from pathlib import Path

from pytauargus.result import TableResult

SRC = Path(__file__).resolve().parent.parent / "src"

META = """\
    <SEPARATOR> ";"
A
    <RECODEABLE>
    <TOTCODE> "Total"
    <CODELIST> "a.cdl"
B
    <RECODEABLE>
    <TOTCODE> "Total"
    <CODELIST> "b.cdl"
Var2
    <NUMERIC>
    <DECIMALS> 0
FreqVar
    <FREQUENCY>
"""

DATA = """\
"R1";"C1";10;2
"R1";"C2";10;2
"R1";"C3";100;10
"R2";"C1";100;10
"R2";"C2";100;10
"R2";"C3";100;10
"""


def _run_mod(tmp_path: Path, min_freq: int) -> dict:
    (tmp_path / "a.cdl").write_text("R1,R1\nR2,R2\n", encoding="utf-8")
    (tmp_path / "b.cdl").write_text("C1,C1\nC2,C2\nC3,C3\n", encoding="utf-8")
    (tmp_path / "meta.rda").write_text(META, encoding="utf-8")
    (tmp_path / "data.tab").write_text(DATA, encoding="utf-8")
    result = tmp_path / f"result_{min_freq}.tab"
    batch = tmp_path / f"mod_{min_freq}.arb"
    batch.write_text(
        '<OPENTABLEDATA> "data.tab"\n'
        '<OPENMETADATA> "meta.rda"\n'
        '<SPECIFYTABLE> "A""B"|"Var2"||\n'
        '<SAFETYRULE> FREQ(5,10)\n'
        '<READTABLE> 1\n'
        f'<SUPPRESS> MOD(1,60,0,0,{min_freq})\n'
        f'<WRITETABLE> (1,5,SO+,"{result.as_posix()}")\n',
        encoding="utf-8",
    )
    # Fresh subprocess per MOD run: HiGHS teardown can be non-deterministic
    # when many solver instances share one process.
    code = (
        "from pytauargus.engine import run_batch; "
        f"run_batch({str(batch)!r})"
    )
    env = dict(os.environ, PYTHONPATH=str(SRC) + os.pathsep + os.environ.get("PYTHONPATH", ""))
    proc = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True, text=True, env=env, cwd=str(tmp_path),
    )
    assert proc.returncode == 0, proc.stderr
    parsed = TableResult(result, ["A", "B"], "Var2")
    return {(row["A"], row["B"]): row["status"] for row in parsed.rows}


def test_mod_min_freq_protects_sum_of_two_non_singleton_unsafe_cells(tmp_path):
    statuses = _run_mod(tmp_path, min_freq=1)
    assert statuses[("R1", "C1")] == "U"
    assert statuses[("R1", "C2")] == "U"
    # Suppressing C3 obscures R1 total - C3, so the sum of the two unsafe
    # cells is no longer derivable from published cells.
    assert statuses[("R1", "C3")] == "M"


def test_mod_without_min_freq_leaves_count_bounds_off(tmp_path):
    statuses = _run_mod(tmp_path, min_freq=0)
    assert statuses[("R1", "C1")] == "U"
    assert statuses[("R1", "C2")] == "U"
    assert statuses[("R1", "C3")] == "S"
