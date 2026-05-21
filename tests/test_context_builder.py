from pathlib import Path
from loto_harness_lab.context.context_builder import ContextBuilder


def test_context_builder(tmp_path: Path):
    f = tmp_path / "README.md"
    f.write_text("hello", encoding="utf-8")
    b = ContextBuilder(tmp_path).build("task", ["README.md"])
    assert b.snippets[0]["content"] == "hello"
