from __future__ import annotations

import re
from typing import Iterable

DEFAULT_SECRET_PATTERNS = [
    r"(?i)(api[_-]?key\s*[=:]\s*)['\"]?[^'\"\s]+",
    r"(?i)(password\s*[=:]\s*)['\"]?[^'\"\s]+",
    r"(?i)(secret\s*[=:]\s*)['\"]?[^'\"\s]+",
    r"(?i)(token\s*[=:]\s*)['\"]?[^'\"\s]+",
    r"postgresql://[^\s]+",
]


class SecretsRedactor:
    """ログ保存前にSecretsらしき文字列をマスクする。"""

    def __init__(self, patterns: Iterable[str] | None = None):
        self.patterns = [re.compile(p) for p in (patterns or DEFAULT_SECRET_PATTERNS)]

    def redact(self, text: str) -> str:
        value = text or ""
        for pattern in self.patterns:
            value = pattern.sub(lambda m: (m.group(1) if m.groups() else "") + "***REDACTED***", value)
        return value
