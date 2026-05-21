from __future__ import annotations

from typing import Any


def to_otel_span_attributes(event: dict[str, Any]) -> dict[str, Any]:
    """TraceEventをOpenTelemetry GenAI風の属性に変換する軽量マッパー。"""
    data = event.get("data", {}) or {}
    return {
        "gen_ai.operation.name": event.get("event_type", "unknown"),
        "gen_ai.system": data.get("provider", "local"),
        "gen_ai.request.model": data.get("model", "unknown"),
        "loto.run_id": event.get("run_id"),
        "loto.component": event.get("component"),
        "loto.level": event.get("level"),
    }
