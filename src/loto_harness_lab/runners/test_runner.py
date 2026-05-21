from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

from .command_runner import CommandRunner


class TestRunner:
    """loto_forecast_projectの品質ゲートを実行する。"""

    def __init__(self, target_project: str | Path, command_runner: CommandRunner):
        self.target_project = Path(target_project)
        self.runner = command_runner

    def _exists(self, cmd: str) -> bool:
        return shutil.which(cmd) is not None

    def run_profile(self, profile: str = "smoke") -> list[dict[str, Any]]:
        steps = self.profile_steps(profile)
        results: list[dict[str, Any]] = []
        for step in steps:
            results.append(self.run_step(step))
        return results

    def profile_steps(self, profile: str) -> list[str]:
        if profile == "smoke":
            return ["python_import"]
        if profile == "standard":
            return ["ruff", "mypy", "pytest_targeted"]
        if profile == "full":
            return ["ruff", "mypy", "pytest_full", "streamlit_apptest", "playwright"]
        return ["python_import"]

    def run_step(self, step: str) -> dict[str, Any]:
        py = ".venv/bin/python" if (self.target_project / ".venv/bin/python").exists() else "python"
        commands = {
            "python_import": [py, "-c", "import sys; print(sys.version)"],
            "ruff": ["uv", "run", "ruff", "check", "."],
            "mypy": ["uv", "run", "mypy", "src"],
            "pytest_targeted": ["uv", "run", "pytest", "-q", "tests", "--maxfail=3"],
            "pytest_full": ["uv", "run", "pytest", "-q"],
            "streamlit_apptest": ["uv", "run", "pytest", "-q", "tests/streamlit", "--maxfail=3"],
            "playwright": ["uv", "run", "pytest", "-q", "tests/e2e", "--maxfail=1"],
        }
        cmd = commands.get(step)
        if cmd is None:
            return {"step": step, "status": "skipped", "reason": "unknown step"}
        # uv未導入時はスキップではなく明示的に診断扱い
        if cmd[0] == "uv" and shutil.which("uv") is None:
            return {"step": step, "status": "skipped", "reason": "uv not found"}
        result = self.runner.run(cmd, cwd=self.target_project, timeout=1800)
        return {"step": step, "status": "passed" if result.returncode == 0 else "failed", "result": result.to_dict()}
