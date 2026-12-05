import os
import subprocess
import sys

from courier_planner.benchmark import results_markdown, run_comparison_suite, save_comparison_results
from courier_planner.validation import run_all_validations

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))


def test_validation_suite_all_pass():
    reports = run_all_validations()
    assert len(reports) == 6
    for r in reports:
        assert r.total > 0 and r.failed == 0, [(c.case, c.detail) for c in r.cases if not c.passed]


def test_benchmark_quick_run(tmp_path):
    res = run_comparison_suite(quick=True)
    assert res["methodology"]["timer"] == "time.perf_counter"
    assert all(r["same_order"] for r in res["sorting"])
    assert all(r["values_match"] for r in res["knapsack"])
    for nn, opt in zip(res["routing"][::2], res["routing"][1::2]):
        assert opt["distance"] <= nn["distance"]
    for section in ("sorting", "knapsack", "routing", "dijkstra"):
        for r in res[section]:
            assert r["avg_ms"] >= 0 and r["median_ms"] >= 0
    save_comparison_results(res, str(tmp_path), charts=True)
    assert (tmp_path / "results.json").exists() and (tmp_path / "knapsack_2d_vs_1d.png").exists()
    assert "2D Knapsack DP" in results_markdown(res)


def run_cli(*args):
    return subprocess.run([sys.executable, "-m", *args], cwd=ROOT, capture_output=True, text=True, timeout=300)


def test_original_pipeline_small_and_large():
    small = run_cli("courier_planner.main")
    assert small.returncode == 0 and "Total Tour Dist:   122 km" in small.stdout
    assert "Priority Yield:    129 points" in small.stdout
    large = run_cli("courier_planner.main", "--dataset", "large")
    assert large.returncode == 0 and "Total Tour Dist:   259 km" in large.stdout
    two = run_cli("courier_planner.main", "--dataset", "large", "--two-opt")
    assert two.returncode == 0 and "after 2-Opt" in two.stdout


def test_validation_cli():
    out = run_cli("courier_planner.validation")
    assert out.returncode == 0 and "[FAIL]" not in out.stdout
