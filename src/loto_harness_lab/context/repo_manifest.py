from __future__ import annotations

import fnmatch
import hashlib
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable


@dataclass
class FileEntry:
    path: str
    size_bytes: int
    suffix: str
    sha256_12: str


class RepoManifest:
    """対象プロジェクトのファイル棚卸しを作る。"""

    DEFAULT_EXCLUDES = [".git/**", ".venv/**", "node_modules/**", ".mypy_cache/**", ".pytest_cache/**", "__pycache__/**", "runs/**", "logs/**", "reports/**"]

    def __init__(self, root: str | Path, excludes: Iterable[str] | None = None):
        self.root = Path(root).resolve()
        self.excludes = list(excludes or self.DEFAULT_EXCLUDES)

    def should_exclude(self, rel: str) -> bool:
        return any(fnmatch.fnmatch(rel, pat) or fnmatch.fnmatch(rel + "/", pat) for pat in self.excludes)

    def build(self, max_files: int = 20000) -> list[FileEntry]:
        entries: list[FileEntry] = []
        if not self.root.exists():
            return entries
        for f in self.root.rglob("*"):
            if len(entries) >= max_files:
                break
            if not f.is_file():
                continue
            rel = f.relative_to(self.root).as_posix()
            if self.should_exclude(rel):
                continue
            try:
                data = f.read_bytes()[:1024 * 1024]
                digest = hashlib.sha256(data).hexdigest()[:12]
                entries.append(FileEntry(rel, f.stat().st_size, f.suffix, digest))
            except Exception:
                continue
        return entries

    def as_dicts(self, max_files: int = 20000) -> list[dict]:
        return [asdict(x) for x in self.build(max_files=max_files)]
