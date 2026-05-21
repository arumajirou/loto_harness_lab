from pathlib import Path

from loto_harness_lab.analytics.research_radar import ResearchRadar


def test_research_radar_generates_outputs(tmp_path: Path) -> None:
    result = ResearchRadar(tmp_path).generate()
    assert result["summary"]["item_count"] >= 5
    assert Path(result["files"]["research_radar_csv"]).exists()
    assert Path(result["files"]["research_priority_graph_html"]).exists()
