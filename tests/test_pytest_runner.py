"""
Tests for courier_planner/pytest_runner.py.

Each test runs a real pytest subprocess on a small temporary test folder with
known outcomes, never on the project's own suite (that would recurse).
"""
import textwrap

from courier_planner.pytest_runner import run_pytest


def make_suite(tmp_path, body):
    tests = tmp_path / "tests"
    tests.mkdir()
    (tests / "test_sample.py").write_text(textwrap.dedent(body))
    return str(tmp_path)


def test_all_passed(tmp_path):
    root = make_suite(tmp_path, """
        def test_a(): assert 1 + 1 == 2
        def test_b(): assert "x".upper() == "X"
    """)
    res = run_pytest(root)
    assert res["status"] == "passed" and res["returncode"] == 0
    assert (res["total"], res["passed"], res["failed"], res["skipped"]) == (2, 2, 0, 0)
    assert res["duration_s"] is not None and res["duration_s"] >= 0
    assert "2 passed" in res["summary"] and res["problems"] == []


def test_failures_and_skips_are_counted_and_named(tmp_path):
    root = make_suite(tmp_path, """
        import pytest
        def test_ok(): pass
        def test_wrong(): assert 2 + 2 == 5, "arithmetic is broken"
        @pytest.mark.skip(reason="not relevant")
        def test_skipped(): pass
        @pytest.fixture
        def broken(): raise RuntimeError("fixture exploded")
        def test_error(broken): pass
    """)
    res = run_pytest(root)
    assert res["status"] == "failed" and res["returncode"] == 1
    assert (res["total"], res["passed"], res["failed"], res["errors"], res["skipped"]) == (4, 1, 2, 1, 1)
    names = {p["test"].split("::")[-1]: p for p in res["problems"]}
    assert set(names) == {"test_wrong", "test_error"}
    assert "arithmetic is broken" in names["test_wrong"]["message"]
    assert names["test_error"]["kind"] == "error"


def test_no_tests_collected_is_an_execution_error(tmp_path):
    root = make_suite(tmp_path, "x = 1\n")
    res = run_pytest(root)
    assert res["status"] == "error" and res["returncode"] == 5
    assert "no tests were collected" in res["message"]


def test_timeout_is_reported_as_execution_error(tmp_path):
    root = make_suite(tmp_path, """
        import time
        def test_slow(): time.sleep(30)
    """)
    res = run_pytest(root, timeout_s=3)
    assert res["status"] == "error" and "did not finish within 3 s" in res["message"]


def test_missing_interpreter_is_handled(tmp_path):
    root = make_suite(tmp_path, "def test_a(): pass\n")
    res = run_pytest(root, python=str(tmp_path / "no-such-python"))
    assert res["status"] == "error" and res["message"].startswith("Could not start pytest")
