from __future__ import annotations


def simple_rubric_score(text: str) -> dict:
    criteria = {
        "has_conclusion": any(k in text for k in ["結論", "summary", "Summary"]),
        "has_risks": any(k in text for k in ["リスク", "risk", "Risk"]),
        "has_tests": any(k in text for k in ["テスト", "pytest", "mypy", "ruff"]),
        "has_next_actions": any(k in text for k in ["次", "Next", "TODO", "アクション"]),
    }
    score = sum(criteria.values()) / len(criteria)
    return {"rubric_score": round(score, 4), "criteria": criteria}
