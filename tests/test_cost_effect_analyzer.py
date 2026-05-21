from __future__ import annotations

import json
from pathlib import Path

from loto_harness_lab.analytics.cost_effect_analyzer import CostEffectAnalyzer


def test_cost_effect_analyzer_generates_outputs(tmp_path: Path) -> None:
    runs = tmp_path / "runs"
    reports = tmp_path / "reports"
    evdir = runs / "run_context" / "model_evidence"
    evdir.mkdir(parents=True)
    (runs / "run_context" / "run_record.json").write_text(json.dumps({"task": "model_execute", "status": "passed"}), encoding="utf-8")
    response = evdir / "response_qwen.md"
    response.write_text("結論: OK。リスクとテストと次のアクションを提示します。" * 10, encoding="utf-8")
    (evdir / "prompt.md").write_text("prompt with context", encoding="utf-8")
    (evdir / "model_evidence.json").write_text(
        json.dumps(
            {
                "run_id": "run_context",
                "status": "passed",
                "context_files": ["README.md"],
                "summary": {"model_count": 1, "ok_count": 1, "total_duration_seconds": 2.0},
                "results": [
                    {
                        "model": "qwen3:latest",
                        "ok": True,
                        "duration_seconds": 2.0,
                        "rubric_score": 0.75,
                        "response_path": str(response),
                        "raw": {"usage": {"total_tokens": 1000, "prompt_tokens": 600, "completion_tokens": 400}},
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    result = CostEffectAnalyzer(runs, reports).generate(limit=10)
    assert result["summary"]["row_count"] == 1
    assert Path(result["files"]["model_cost_effect_csv"]).exists()
    assert Path(result["files"]["model_cost_benefit_sankey_html"]).exists()
    assert result["rows"][0]["contribution_rate"] > 0
