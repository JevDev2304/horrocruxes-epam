import json
import time
from pathlib import Path

REPORTS_DIR = Path(__file__).parent.parent / "reports"
_results = []


def pytest_runtest_logreport(report):
    if report.when == "call":
        _results.append({
            "test": report.nodeid,
            "passed": report.passed,
            "skipped": report.skipped,
            "failed": report.failed,
            "duration_s": round(report.duration, 2),
        })


def pytest_sessionfinish(session, exitstatus):
    if not _results:
        return
    REPORTS_DIR.mkdir(exist_ok=True)
    out = REPORTS_DIR / "geval_results.json"
    payload = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "total": len(_results),
        "passed": sum(1 for r in _results if r["passed"]),
        "failed": sum(1 for r in _results if r["failed"]),
        "skipped": sum(1 for r in _results if r["skipped"]),
        "results": _results,
    }
    out.write_text(json.dumps(payload, indent=2))
    print(f"\n📄 Resultados guardados en {out}")
