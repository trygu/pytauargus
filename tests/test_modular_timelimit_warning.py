"""MOD time-limit truncation warning (engine 248731c contract).

``HiTaSCtrl.time_limited_solves()`` (engine PR 106) reports how many
subtable solves in the last ``a_hitas``/``full_jj`` run ended on the
max-time limit. A truncated modular run still returns the best
suppression pattern found so far; pytauargus surfaces a warning so the
user knows the pattern is not a completed solve and can raise the
max-time value in the ``MOD(...)`` suppress string if truncation was
unintended. The max-time limit is measured in monotonic wall-clock
time on every OS.

Native pybind11 instances are read-only, so the HiTaS calls are
exercised through a TauProxy patch (the established pattern from
test_error_contract_51.py); a real end-to-end time-limit expiry is not
feasible in a unit test.
"""

import pytest

from pytauargus.batch import Suppress
from pytauargus.engine import run_batch

from conftest import DATA
from test_error_contract_51 import TauProxy


ARB = DATA / "TestRecode.arb"


@pytest.fixture()
def engine():
    """Computed tables from the standard fixture (before suppression)."""
    return run_batch(ARB)


def _patch_hitas(engine, monkeypatch, **overrides):
    monkeypatch.setattr(engine, "_hitas", TauProxy(engine._hitas, overrides))


def _patch_tau(engine, monkeypatch, **overrides):
    monkeypatch.setattr(engine, "_tau", TauProxy(engine._tau, overrides))


def _mod_command():
    return Suppress(kind="MOD", tab_no=1, mod_max_time=60)


def _warnings(caplog):
    return [r.getMessage()
            for r in caplog.records
            if r.levelname == "WARNING"]


def test_warning_when_solves_hit_time_limit(engine, monkeypatch, caplog):
    _patch_hitas(engine, monkeypatch,
                 a_hitas=lambda **k: 0,
                 time_limited_solves=lambda: 3)
    _patch_tau(engine, monkeypatch, set_secondary_hitas=lambda tab: (True, 1))
    with caplog.at_level("WARNING", logger="pytauargus.engine"):
        engine.suppress(_mod_command())
    msgs = _warnings(caplog)
    assert any(
        "3 subtable" in m
        and "max-time limit" in m
        and "best found" in m
        and "MOD(" in m
        for m in msgs
    )


def test_no_warning_when_all_solves_completed(engine, monkeypatch, caplog):
    _patch_hitas(engine, monkeypatch,
                 a_hitas=lambda **k: 0,
                 time_limited_solves=lambda: 0)
    _patch_tau(engine, monkeypatch, set_secondary_hitas=lambda tab: (True, 1))
    with caplog.at_level("WARNING", logger="pytauargus.engine"):
        engine.suppress(_mod_command())
    assert _warnings(caplog) == []
