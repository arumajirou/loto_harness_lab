from __future__ import annotations


def render_research_report(topic: str, findings: list[dict]) -> str:
    lines = [f"# Research Report: {topic}", "", "## Findings"]
    for f in findings:
        lines.append(f"- {f}")
    return "\n".join(lines)
