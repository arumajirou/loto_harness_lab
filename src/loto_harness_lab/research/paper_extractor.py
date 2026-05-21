from __future__ import annotations


def extract_paper_metadata(text: str) -> dict:
    return {"title_guess": text.splitlines()[0][:120] if text.splitlines() else "", "chars": len(text)}
