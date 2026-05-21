from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path


@dataclass
class DbRiskFinding:
    path: str
    line_no: int
    line: str
    pattern: str
    severity: str


class DbWriteGuard:
    """SQLやPython内の危険なDB書き込み・破壊操作を検出する。"""

    DEFAULT_PATTERNS = [
        r"\bDROP\s+DATABASE\b",
        r"\bDROP\s+SCHEMA\b",
        r"\bDROP\s+TABLE\b",
        r"\bTRUNCATE\b",
        r"\bDELETE\s+FROM\b",
        r"\bUPDATE\s+\w+\s+SET\b",
    ]

    def __init__(self, patterns: list[str] | None = None):
        self.patterns = [re.compile(p, re.IGNORECASE) for p in (patterns or self.DEFAULT_PATTERNS)]

    def scan_text(self, text: str, path: str = "<text>") -> list[DbRiskFinding]:
        findings: list[DbRiskFinding] = []
        for i, line in enumerate(text.splitlines(), start=1):
            for p in self.patterns:
                if p.search(line):
                    findings.append(DbRiskFinding(path, i, line.strip(), p.pattern, "high"))
        return findings

    def scan_paths(self, paths: list[str | Path]) -> list[DbRiskFinding]:
        findings: list[DbRiskFinding] = []
        for root in paths:
            p = Path(root)
            files = [p] if p.is_file() else list(p.rglob("*")) if p.exists() else []
            for f in files:
                if f.is_file() and f.suffix.lower() in {".sql", ".py", ".yaml", ".yml", ".md"}:
                    try:
                        findings.extend(self.scan_text(f.read_text(encoding="utf-8", errors="ignore"), str(f)))
                    except Exception:
                        continue
        return findings
