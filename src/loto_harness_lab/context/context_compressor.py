from __future__ import annotations


def compress_text(text: str, max_chars: int = 12000) -> str:
    """先頭・末尾を残す単純圧縮。"""
    if len(text) <= max_chars:
        return text
    head = max_chars // 2
    tail = max_chars - head
    return text[:head] + "\n...<COMPRESSED>...\n" + text[-tail:]
