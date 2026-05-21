from __future__ import annotations


def grade_check_results(results: list[dict]) -> dict:
    total = len(results)
    failed = sum(1 for r in results if r.get("status") == "failed")
    skipped = sum(1 for r in results if r.get("status") == "skipped")
    passed = total - failed - skipped
    return {
        "total_checks": total,
        "passed_checks": passed,
        "failed_checks": failed,
        "skipped_checks": skipped,
        "pass_rate": round(passed / total, 4) if total else 0.0,
        "passed": failed == 0,
    }
