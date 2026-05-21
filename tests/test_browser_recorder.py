from __future__ import annotations

import json
from pathlib import Path

from loto_harness_lab.browser.browser_recorder import BrowserRecorder, playwright_diagnostics


def test_browser_action_loader_from_json() -> None:
    actions = BrowserRecorder.load_actions(actions_json='[{"type":"goto","url":"http://example.com"},{"type":"screenshot","name":"home"}]')
    assert actions[0]["type"] == "goto"
    assert actions[1]["name"] == "home"


def test_browser_action_loader_from_file(tmp_path: Path) -> None:
    p = tmp_path / "actions.json"
    p.write_text(json.dumps([{"type": "wait", "ms": 10}]), encoding="utf-8")
    actions = BrowserRecorder.load_actions(actions_file=str(p))
    assert actions == [{"type": "wait", "ms": 10}]


def test_browser_diagnostics_shape() -> None:
    diag = playwright_diagnostics()
    assert "playwright_python_available" in diag
    assert "chromium_install_hint" in diag
