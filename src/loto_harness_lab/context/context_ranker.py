from __future__ import annotations


def rank_paths(task: str, paths: list[str]) -> list[str]:
    """キーワード一致で単純に関連パスを並べ替える。"""
    words = {w.lower() for w in task.replace("/", " ").replace("_", " ").split() if len(w) >= 3}

    def score(p: str) -> int:
        low = p.lower()
        return sum(1 for w in words if w in low)

    return sorted(paths, key=score, reverse=True)
