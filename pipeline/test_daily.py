import sys

from pipeline.daily import run_all

PY = sys.executable


def test_stops_at_first_failure_and_records_each_step():
    seen = []
    steps = [
        ("a", [PY, "-c", "print('hello')"], None, 30),
        ("b", [PY, "-c", "import sys; sys.exit(3)"], None, 30),
        ("c", [PY, "-c", "print('never')"], None, 30),
    ]
    ok = run_all(steps, lambda name, status, wall, mono, tail: seen.append((name, status)))
    assert ok is False and seen == [("a", "ok"), ("b", "failed")]


def test_all_ok():
    seen = []
    ok = run_all([("a", [PY, "-c", "pass"], None, 30)], lambda name, status, wall, mono, tail: seen.append(status))
    assert ok is True and seen == ["ok"]


def test_a_timeout_is_a_failure():
    seen = []
    steps = [("slow", [PY, "-c", "import time; time.sleep(10)"], None, 1)]
    ok = run_all(steps, lambda name, status, wall, mono, tail: seen.append((status, tail)))
    assert ok is False and seen[0][0] == "failed" and "timed out" in seen[0][1]


def test_diagnostics_never_raises():
    from pipeline.daily import diagnostics

    assert isinstance(diagnostics(), str)


def test_nonfatal_failure_continues():
    from pipeline import daily

    seen = []
    daily.NONFATAL.add("soft")
    try:
        steps = [("soft", [PY, "-c", "import sys; sys.exit(1)"], None, 30), ("after", [PY, "-c", "pass"], None, 30)]
        ok = run_all(steps, lambda name, status, wall, mono, tail: seen.append((name, status)))
    finally:
        daily.NONFATAL.discard("soft")
    assert ok is True and seen == [("soft", "failed"), ("after", "ok")]


def test_pair_models_are_isolated_from_the_daily_build():
    from pipeline.daily import STEPS

    cmds = {s[0]: s[1] for s in STEPS}
    assert "--exclude" in cmds["dbt_build"] and "fct_market_pair_gaps+" in cmds["dbt_build"]
    assert "--select" in cmds["dbt_pairs"] and STEPS[-1][0] == "dbt_pairs"
    assert len(STEPS) == 12


def test_cancel_returns_text():
    from pipeline.daily import cancel_dbt_queries

    assert isinstance(cancel_dbt_queries(), str)
