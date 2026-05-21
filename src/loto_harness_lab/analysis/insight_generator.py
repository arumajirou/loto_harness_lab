from __future__ import annotations


def generate_insights(metrics: dict) -> list[str]:
    insights: list[str] = []
    if metrics.get("failed_checks", 0) > 0:
        insights.append("品質ゲートに失敗があります。stderrと対象テストを優先確認してください。")
    if metrics.get("safety_score", 1.0) < 1.0:
        insights.append("DBまたは危険操作に関する安全リスクがあります。dry-runと承認フローを確認してください。")
    if metrics.get("smape", 0) > 20:
        insights.append("sMAPEが高めです。外生変数、分割期間、モデル選択を再検証してください。")
    if not insights:
        insights.append("重大な劣化シグナルは見つかりませんでした。")
    return insights
