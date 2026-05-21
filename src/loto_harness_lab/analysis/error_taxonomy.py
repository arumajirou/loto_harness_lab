from __future__ import annotations


def classify_error(stderr: str) -> str:
    s = (stderr or "").lower()
    if "module not found" in s or "importerror" in s:
        return "dependency/import"
    if "timeout" in s:
        return "timeout"
    if "connection" in s or "refused" in s:
        return "connection"
    if "permission" in s:
        return "permission"
    if "assert" in s or "failed" in s:
        return "test_failure"
    return "unknown"
