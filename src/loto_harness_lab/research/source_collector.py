from __future__ import annotations

from pathlib import Path


def collect_local_sources(docs_dir: str | Path) -> list[dict]:
    root = Path(docs_dir)
    out = []
    if not root.exists():
        return out
    for f in root.rglob("*.md"):
        out.append({"path": str(f), "size_bytes": f.stat().st_size})
    return out
