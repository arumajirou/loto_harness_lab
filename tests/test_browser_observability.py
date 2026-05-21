from __future__ import annotations

import json
from pathlib import Path

from loto_harness_lab.browser.browser_recorder import _detect_page_error
from loto_harness_lab.observability.run_artifact_store import RunArtifactStore
from loto_harness_lab.observability.run_index import RunIndex


def test_detect_internal_server_error() -> None:
    assert _detect_page_error("Internal Server Error") is not None
    assert _detect_page_error("Loto Harness Lab") is None


def test_run_index_browser_status_from_recording(tmp_path: Path) -> None:
    store = RunArtifactStore(tmp_path)
    run = store.create_run("browser_record", "/target", "/lab", "browser")
    store.write_json(
        run.run_id,
        "browser_recording.json",
        {"ok": False, "duration_seconds": 1.23, "screenshots": ["a.png", "b.png"]},
    )
    row = RunIndex(tmp_path).build_rows()[0]
    assert row["status"] == "failed"
    assert row["primary_metric"] == "browser_screenshot_count"
    assert row["primary_value"] == 2
