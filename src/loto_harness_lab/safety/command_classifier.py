from __future__ import annotations

import re
import shlex
from dataclasses import dataclass


@dataclass
class CommandRisk:
    level: str
    category: str
    reason: str
    blocked: bool = False


class CommandClassifier:
    """shellコマンドの危険度を簡易分類する。"""

    def __init__(self, allow_commands: list[str] | None = None, deny_patterns: list[str] | None = None):
        self.allow_commands = set(allow_commands or [])
        self.deny_patterns = [re.compile(p) for p in (deny_patterns or [])]

    def classify(self, command: list[str] | str) -> CommandRisk:
        text = command if isinstance(command, str) else " ".join(shlex.quote(str(x)) for x in command)
        for p in self.deny_patterns:
            if p.search(text):
                return CommandRisk("critical", "denied_pattern", f"deny pattern matched: {p.pattern}", True)
        tokens = shlex.split(text) if isinstance(command, str) else [str(x) for x in command]
        if not tokens:
            return CommandRisk("low", "empty", "empty command")
        exe = tokens[0]
        if exe in {"rm", "rmdir"}:
            return CommandRisk("high", "destructive_shell", "remove command requires approval", True)
        if exe in {"pip", "npm", "apt", "apt-get", "winget", "conda"} or (exe == "uv" and "add" in tokens):
            return CommandRisk("medium", "package_install", "package install requires approval", True)
        if exe in {"curl", "wget", "ssh", "scp"}:
            return CommandRisk("medium", "network_access", "network command requires approval", True)
        if exe == "git" and any(x in tokens for x in ["reset", "clean", "push"]):
            return CommandRisk("high", "git_rewrite", "git rewrite/push requires approval", True)
        if self.allow_commands and exe not in self.allow_commands:
            return CommandRisk("medium", "unknown_command", f"command is not in allowlist: {exe}", False)
        return CommandRisk("low", "safe_candidate", "allowed command", False)
