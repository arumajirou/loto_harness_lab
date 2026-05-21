from __future__ import annotations

import json
from collections import Counter
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import plotly.graph_objects as go


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class PageAuditRow:
    page: str
    path: str
    status: str
    placeholder_count: int
    button_count: int
    plotly_count: int
    dataframe_count: int
    image_count: int
    risk: str
    recommendation: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class AppAuditor:
    """Streamlitページの空タブ・プレースホルダー・操作不足を静的に検査する。"""

    def __init__(self, lab_dir: str | Path, reports_dir: str | Path):
        self.lab_dir = Path(lab_dir)
        self.reports_dir = Path(reports_dir)
        self.pages_dir = self.lab_dir / "src" / "loto_harness_lab" / "dashboard" / "pages"
        self.output_dir = self.reports_dir / "app_audit"
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def collect(self) -> list[PageAuditRow]:
        rows: list[PageAuditRow] = []
        for page in sorted(self.pages_dir.glob("*.py")):
            text = page.read_text(encoding="utf-8", errors="ignore")
            placeholder_count = text.count("プレースホルダー") + text.lower().count("placeholder")
            button_count = text.count("st.button") + text.count("st.form_submit_button")
            plotly_count = text.count("st.plotly_chart") + text.count("components.html")
            dataframe_count = text.count("st.dataframe") + text.count("st.table")
            image_count = text.count("st.image")
            has_real_content = (button_count + plotly_count + dataframe_count + image_count) > 0
            if placeholder_count and not has_real_content:
                status = "empty_placeholder"
                risk = "high"
                rec = "データ読込、実行ボタン、サンプル表示、生成コマンドを追加してください。"
            elif not has_real_content:
                status = "thin"
                risk = "medium"
                rec = "最低1つの表、グラフ、または操作ボタンを追加してください。"
            else:
                status = "ok"
                risk = "low"
                rec = "現状維持。必要に応じて空データ時の誘導を強化してください。"
            rows.append(PageAuditRow(page.name, str(page), status, placeholder_count, button_count, plotly_count, dataframe_count, image_count, risk, rec))
        return rows

    def write_graphs(self, rows: list[PageAuditRow]) -> dict[str, str]:
        files: dict[str, str] = {}
        status_path = self.output_dir / "app_page_status.html"
        c = Counter(r.status for r in rows)
        fig = go.Figure(data=[go.Pie(labels=list(c.keys()), values=list(c.values()), hole=0.35)])
        fig.update_layout(title="WebApp page status")
        fig.write_html(status_path, include_plotlyjs="cdn")
        files["page_status_html"] = str(status_path)

        matrix_path = self.output_dir / "app_page_feature_matrix.html"
        fig2 = go.Figure(data=go.Heatmap(
            z=[[r.button_count, r.plotly_count, r.dataframe_count, r.image_count, r.placeholder_count] for r in rows],
            x=["buttons", "graphs", "tables", "images", "placeholders"],
            y=[r.page for r in rows],
            colorscale="Viridis",
        ))
        fig2.update_layout(title="Page feature matrix")
        fig2.write_html(matrix_path, include_plotlyjs="cdn")
        files["page_feature_matrix_html"] = str(matrix_path)
        return files

    def generate(self) -> dict[str, Any]:
        rows = self.collect()
        row_dicts = [r.to_dict() for r in rows]
        graphs = self.write_graphs(rows)
        json_path = self.output_dir / "app_audit.json"
        analysis_path = self.output_dir / "app_audit_analysis.json"
        csv_path = self.output_dir / "app_audit.csv"
        if row_dicts:
            import csv
            with csv_path.open("w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=list(row_dicts[0].keys()))
                writer.writeheader(); writer.writerows(row_dicts)
        else:
            csv_path.write_text("", encoding="utf-8")
        json_path.write_text(json.dumps(row_dicts, ensure_ascii=False, indent=2), encoding="utf-8")
        summary = {
            "created_at": utc_now(),
            "page_count": len(rows),
            "status_counts": dict(Counter(r.status for r in rows)),
            "high_risk_pages": [r.page for r in rows if r.risk == "high"],
            "recommendations": [r.recommendation for r in rows if r.risk != "low"][:10],
        }
        result = {"summary": summary, "files": {"app_audit_csv": str(csv_path), "app_audit_json": str(json_path), "analysis_json": str(analysis_path), **graphs}, "rows": row_dicts}
        analysis_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        return result
