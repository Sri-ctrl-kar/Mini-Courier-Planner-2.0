"""
pytest_runner.py - Runs the project's automated pytest suite on demand.

Used by the dashboard's "Automated Pytest Results" section. The suite is
executed in a separate process with the current Python interpreter, and the
counts are read from pytest's JUnit XML report rather than parsed from console
text. Nothing here is cached or hardcoded: every result comes from a real run.

This is separate from courier_planner/validation.py, which contains the
application's own algorithm validation checks.
"""

import os
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from datetime import datetime
from typing import Dict, List, Optional

DEFAULT_TIMEOUT_S = 300
MAX_OUTPUT_CHARS = 60_000

# pytest exit codes: 0 all passed, 1 some tests failed; anything else means the
# run itself did not complete normally (interrupted, internal error, usage
# error, no tests collected).
EXIT_MEANING = {2: "test execution was interrupted", 3: "pytest internal error",
                4: "pytest command-line usage error", 5: "no tests were collected"}


def _first_line(text: Optional[str], limit: int = 300) -> str:
    line = (text or "").strip().splitlines()[0] if (text or "").strip() else ""
    return line if len(line) <= limit else line[:limit] + "…"


def parse_junit_xml(path: str) -> Dict:
    """Reads totals and failure details from a pytest JUnit XML report."""
    root = ET.parse(path).getroot()
    suites = [root] if root.tag == "testsuite" else root.findall("testsuite")
    totals = {"total": 0, "failures": 0, "errors": 0, "skipped": 0, "duration_s": 0.0}
    problems: List[Dict] = []
    for suite in suites:
        totals["total"] += int(suite.get("tests", 0))
        totals["failures"] += int(suite.get("failures", 0))
        totals["errors"] += int(suite.get("errors", 0))
        totals["skipped"] += int(suite.get("skipped", 0))
        totals["duration_s"] += float(suite.get("time", 0.0))
        for case in suite.iter("testcase"):
            for kind in ("failure", "error"):
                node = case.find(kind)
                if node is not None:
                    name = f"{case.get('classname', '')}::{case.get('name', '')}".strip(":")
                    problems.append({"test": name, "kind": kind,
                                     "message": _first_line(node.get("message") or node.text)})
    totals["problems"] = problems
    return totals


def run_pytest(project_root: str, test_path: str = "tests",
               timeout_s: int = DEFAULT_TIMEOUT_S, python: Optional[str] = None) -> Dict:
    """
    Executes pytest in a subprocess and returns a result dictionary.

    status is one of:
      "passed" - every collected test passed (skips allowed)
      "failed" - the run completed and at least one test failed or errored
      "error"  - pytest could not complete (timeout, crash, no tests, missing report)
    """
    started = datetime.now()
    result: Dict = {"timestamp": started.strftime("%Y-%m-%d %H:%M:%S"), "status": "error",
                    "total": 0, "passed": 0, "failed": 0, "errors": 0, "skipped": 0,
                    "duration_s": None, "wall_s": None, "returncode": None,
                    "summary": "", "problems": [], "output": "", "message": ""}
    python = python or sys.executable
    with tempfile.TemporaryDirectory() as tmp:
        xml_path = os.path.join(tmp, "pytest-report.xml")
        cmd = [python, "-m", "pytest", test_path, "-q", "-rfE", "-p", "no:cacheprovider",
               f"--junitxml={xml_path}", "-o", "junit_family=xunit2"]
        result["command"] = " ".join(["python"] + cmd[1:-3] + ["--junitxml=<temp file>"])
        t0 = time.perf_counter()
        try:
            proc = subprocess.run(cmd, cwd=project_root, capture_output=True, text=True,
                                  timeout=timeout_s, env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
        except subprocess.TimeoutExpired as exc:
            result["wall_s"] = time.perf_counter() - t0
            out = exc.stdout if isinstance(exc.stdout, str) else (exc.stdout or b"").decode("utf-8", "replace")
            result["output"] = out[-MAX_OUTPUT_CHARS:]
            result["message"] = f"pytest did not finish within {timeout_s} s and was stopped."
            return result
        except OSError as exc:
            result["wall_s"] = time.perf_counter() - t0
            result["message"] = f"Could not start pytest: {exc}"
            return result
        result["wall_s"] = time.perf_counter() - t0
        result["returncode"] = proc.returncode
        output = (proc.stdout or "") + (("\n--- stderr ---\n" + proc.stderr) if proc.stderr.strip() else "")
        result["output"] = output[-MAX_OUTPUT_CHARS:]
        lines = [ln.strip() for ln in (proc.stdout or "").splitlines() if ln.strip()]
        result["summary"] = lines[-1] if lines else ""

        if not os.path.exists(xml_path):
            result["message"] = (f"pytest exited with code {proc.returncode} "
                                 f"({EXIT_MEANING.get(proc.returncode, 'no report produced')}).")
            return result
        try:
            report = parse_junit_xml(xml_path)
        except (ET.ParseError, ValueError) as exc:
            result["message"] = f"Could not read the pytest report: {exc}"
            return result

    result.update(total=report["total"], skipped=report["skipped"], errors=report["errors"],
                  failed=report["failures"] + report["errors"], duration_s=report["duration_s"],
                  problems=report["problems"])
    result["passed"] = result["total"] - result["failed"] - result["skipped"]
    if proc.returncode == 0 and result["failed"] == 0 and result["total"] > 0:
        result["status"] = "passed"
    elif proc.returncode == 1 and result["failed"] > 0:
        result["status"] = "failed"
    else:
        result["message"] = (f"pytest exited with code {proc.returncode} "
                             f"({EXIT_MEANING.get(proc.returncode, 'unexpected result')}).")
    return result
