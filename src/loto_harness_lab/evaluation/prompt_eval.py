from __future__ import annotations

from loto_harness_lab.evaluation.rubric_grader import simple_rubric_score


def evaluate_prompt_output(output: str) -> dict:
    return simple_rubric_score(output)
