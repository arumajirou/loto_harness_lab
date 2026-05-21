from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

from .command_runner import CommandRunner


class ForecastRunner:
    """loto_forecast_project内の予測CLIや実験スクリプトを呼び出すための拡張ポイント。"""

    def __init__(self, target_project: str | Path, command_runner: CommandRunner):
        self.target_project = Path(target_project)
        self.runner = command_runner

    def run_custom(self, args: list[str], timeout: int = 3600) -> dict[str, Any]:
        result = self.runner.run(args, cwd=self.target_project, timeout=timeout)
        return result.to_dict()
