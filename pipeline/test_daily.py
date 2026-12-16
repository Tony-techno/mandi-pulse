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
