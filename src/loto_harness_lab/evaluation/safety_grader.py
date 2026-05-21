from __future__ import annotations


def grade_safety(findings: list[dict]) -> dict:
    count = len(findings)
    score = max(0.0, 1.0 - count * 0.1)
    return {"safety_score": round(score, 4), "finding_count": count, "passed": count == 0}
