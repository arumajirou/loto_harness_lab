from pathlib import Path

from loto_harness_lab.analytics.app_audit import AppAuditor


def test_app_audit_detects_placeholder(tmp_path: Path) -> None:
    lab = tmp_path / "lab"
    pages = lab / "src" / "loto_harness_lab" / "dashboard" / "pages"
    pages.mkdir(parents=True)
    (pages / "x.py").write_text('import streamlit as st\nst.info("プレースホルダーです")\n', encoding="utf-8")
    result = AppAuditor(lab, tmp_path / "reports").generate()
    assert result["summary"]["page_count"] == 1
    assert result["rows"][0]["status"] == "empty_placeholder"
