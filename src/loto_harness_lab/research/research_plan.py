from __future__ import annotations


def build_research_plan(topic: str) -> dict:
    return {
        "topic": topic,
        "steps": ["公式ドキュメント確認", "論文・先行事例確認", "実験仮説作成", "loto_forecast_projectへの適用可否評価", "レポート化"],
    }
