import sys

from pipeline.daily import run_all


def test_stops_at_first_failure_and_records_each_step():
    seen = []
    steps = [
        ("a", [sys.executable, "-c", "print('hello')"], None),
        ("b", [sys.executable, "-c", "import sys; sys.exit(3)"], None),
        ("c", [sys.executable, "-c", "print('never')"], None),
    ]
    ok = run_all(steps, lambda name, status, secs, tail: seen.append((name, status)))
    assert ok is False
    assert seen == [("a", "ok"), ("b", "failed")]


def test_all_ok():
    seen = []
    ok = run_all([("a", [sys.executable, "-c", "pass"], None)], lambda *a: seen.append(a[:2]))
    assert ok is True and seen == [("a", "ok")]
