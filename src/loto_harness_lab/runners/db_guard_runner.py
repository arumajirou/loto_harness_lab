from __future__ import annotations

from pathlib import Path

from loto_harness_lab.safety.db_write_guard import DbWriteGuard


class DbGuardRunner:
    def __init__(self):
        self.guard = DbWriteGuard()

    def scan_project(self, target_project: str | Path) -> list[dict]:
        findings = self.guard.scan_paths([Path(target_project) / "sql", Path(target_project) / "src"])
        return [f.__dict__ for f in findings]
