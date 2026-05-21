from __future__ import annotations

from pathlib import Path
from typing import Any

from .command_classifier import CommandClassifier, CommandRisk
from .db_write_guard import DbWriteGuard, DbRiskFinding
from .secrets_redactor import SecretsRedactor


class PolicyEngine:
    """policy.yamlに基づき安全検査を行う。"""

    def __init__(self, policy_config: dict[str, Any] | None = None):
        cfg = (policy_config or {}).get("policy", policy_config or {})
        self.cfg = cfg
        self.classifier = CommandClassifier(
            allow_commands=cfg.get("allow_shell_commands", []),
            deny_patterns=cfg.get("deny_command_patterns", []),
        )
        self.redactor = SecretsRedactor(cfg.get("secret_patterns"))
        self.db_guard = DbWriteGuard(cfg.get("deny_sql_patterns"))

    def classify_command(self, command: list[str] | str) -> CommandRisk:
        return self.classifier.classify(command)

    def scan_db_risks(self, paths: list[str | Path]) -> list[DbRiskFinding]:
        return self.db_guard.scan_paths(paths)

    def redact(self, text: str) -> str:
        return self.redactor.redact(text)
