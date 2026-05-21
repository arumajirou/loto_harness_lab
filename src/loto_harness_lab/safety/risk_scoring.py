from __future__ import annotations


def score_risk(findings_count: int, blocked_commands: int = 0, failed_checks: int = 0) -> float:
    """0.0〜1.0でリスクを簡易スコア化する。"""
    raw = findings_count * 0.08 + blocked_commands * 0.15 + failed_checks * 0.12
    return round(min(1.0, raw), 4)
