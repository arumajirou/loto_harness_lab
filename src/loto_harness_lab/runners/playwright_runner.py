from __future__ import annotations

from pathlib import Path

from .command_runner import CommandRunner


class PlaywrightRunner:
    def __init__(self, target_project: str | Path, command_runner: CommandRunner):
        self.target_project = Path(target_project)
        self.runner = command_runner

    def run_e2e(self):
        return self.runner.run(["uv", "run", "pytest", "-q", "tests/e2e", "--maxfail=1"], cwd=self.target_project, timeout=1800)
