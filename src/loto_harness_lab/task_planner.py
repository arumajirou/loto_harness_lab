from __future__ import annotations


def plan_task(task: str) -> dict:
    return {
        "task": task,
        "steps": ["情報収集", "安全検査", "実装/解析", "品質ゲート", "Ollamaレビュー", "レポート作成"],
    }
