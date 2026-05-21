from __future__ import annotations

from pathlib import Path

from .context_schema import ContextBundle


class ContextBuilder:
    """タスクに必要なファイル断片を集める。"""

    def __init__(self, target_project: str | Path, max_chars: int = 60000, file_max_chars: int = 12000):
        self.target_project = Path(target_project)
        self.max_chars = max_chars
        self.file_max_chars = file_max_chars

    def build(self, task: str, context_files: list[str] | None = None) -> ContextBundle:
        bundle = ContextBundle(task=task, target_project=str(self.target_project))
        used = 0
        for file_name in context_files or []:
            p = Path(file_name)
            if not p.is_absolute():
                p = self.target_project / p
            if not p.exists() or not p.is_file():
                continue
            text = p.read_text(encoding="utf-8", errors="ignore")[: self.file_max_chars]
            if used + len(text) > self.max_chars:
                break
            bundle.snippets.append({"path": str(p), "content": text})
            used += len(text)
        bundle.metadata["chars"] = used
        return bundle

    def to_prompt_context(self, bundle: ContextBundle) -> str:
        parts = [f"# Task\n{bundle.task}\n", f"# Target Project\n{bundle.target_project}\n"]
        for s in bundle.snippets:
            parts.append(f"\n# File: {s['path']}\n```\n{s['content']}\n```\n")
        return "\n".join(parts)
