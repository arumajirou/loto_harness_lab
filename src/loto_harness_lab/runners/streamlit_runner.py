from __future__ import annotations

from pathlib import Path

from .command_runner import CommandRunner


class StreamlitRunner:
    def __init__(self, command_runner: CommandRunner):
        self.runner = command_runner

    def health_check(self, url: str = "http://localhost:8501/_stcore/health"):
        return self.runner.run(["python", "-c", f"import urllib.request; print(urllib.request.urlopen('{url}', timeout=3).read().decode())"])
