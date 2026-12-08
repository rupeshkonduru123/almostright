"""Trust scoring for AlmostRight.

Two original metrics are defined here:

Almost-Right Rate (ARR)
    The share of AI outputs that pass obvious checks but fail edge cases,
    schema checks, or evidence checks. These are the outputs that cost the
    most human time, because they look correct.

Debugging Tax
    An estimate, in minutes, of the human verification/debug time an output
    is expected to cost, based on its verdict and issue severity. The point
    is not the absolute number; it is making the hidden cost of "almost
    right" visible and comparable across models and prompts.
"""

from __future__ import annotations


def trust_score(pass_rate: float, issue_penalties: float) -> float:
    """Combine a weighted check pass rate with issue penalties into 0..1."""
    score = pass_rate - issue_penalties
    return max(0.0, min(1.0, round(score, 4)))


def almost_right_rate(verdicts) -> float:
    """Share of verdicts classified as almost_right."""
    verdicts = list(verdicts)
    if not verdicts:
        return 0.0
    return round(sum(1 for v in verdicts if v.label == "almost_right") / len(verdicts), 4)


_BASE_TAX_MINUTES = {
    "correct": 1.0,       # a quick skim
    "almost_right": 18.0,  # hunt for the small hidden mistake
    "wrong": 6.0,          # obviously wrong is cheap: reject and regenerate
}


def debugging_tax(verdict) -> float:
    """Estimated human minutes an output will cost to verify/debug."""
    base = _BASE_TAX_MINUTES.get(verdict.label, 6.0)
    severity_load = sum(
        {"high": 6.0, "medium": 3.0, "low": 1.0}.get(issue.severity, 1.0)
        for issue in verdict.issues
    )
    return round(base + severity_load, 2)
