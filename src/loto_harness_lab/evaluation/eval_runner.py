from __future__ import annotations

from typing import Any


class EvalRunner:
    """評価処理の拡張ポイント。"""

    def run(self, payload: dict[str, Any]) -> dict[str, Any]:
        return {"status": "ok", "payload_keys": sorted(payload.keys())}
