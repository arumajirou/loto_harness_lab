from __future__ import annotations

from pathlib import Path

from .command_runner import CommandRunner


class CodexRunner:
    """Codex CLIを呼び出す薄いラッパー。"""

    def __init__(self, command_runner: CommandRunner, codex_command: str = "codex"):
        self.runner = command_runner
        self.codex_command = codex_command

    def exec_prompt(self, prompt: str, cwd: str | Path, timeout: int = 1800):
        # 環境によりCodex CLIの引数仕様が異なるため、最小の `exec` だけをラップする。
        return self.runner.run([self.codex_command, "exec", prompt], cwd=cwd, timeout=timeout)
