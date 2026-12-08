"""AlmostRight benchmark: AlmostBench.

200 labelled AI outputs (80 correct, 100 almost-right, 20 wrong) across
code (100), SQL (60), and analytics answers (40). Code scenarios are
paired: a correct implementation and an almost-right twin that passes
the obvious tests and fails an edge case. A naive reviewer who accepts AI output at face
value accepts everything. AlmostRight is scored on:

- detection rate on almost-right outputs (the expensive ones),
- false-positive rate on correct outputs (the trust killers),
- mean trust score by label (separation),
- estimated debugging tax saved per output.
"""

from __future__ import annotations

import json
from pathlib import Path

from .checker import Verifier
from .scoring import almost_right_rate

_SCENARIOS = Path(__file__).parent / "bench" / "scenarios.json"


def load_scenarios() -> list:
    return json.loads(_SCENARIOS.read_text())["scenarios"]


def run_benchmark(verbose: bool = False) -> dict:
    verifier = Verifier()
    rows = []
    for scenario in load_scenarios():
        if scenario["kind"] == "code":
            verdict = verifier.verify_code(scenario["code"], scenario["function"], scenario["tests"])
        elif scenario["kind"] == "sql":
            verdict = verifier.verify_sql(scenario["sql"], scenario["schema"])
        else:
            verdict = verifier.verify_answer(scenario["answer"], scenario["evidence"])
        rows.append((scenario, verdict))
        if verbose:
            print(f"[{verdict.label:12s}] {scenario['id']:34s} "
                  f"expected={scenario['label']:12s} trust={verdict.trust:.2f} "
                  f"tax={verdict.debugging_tax_minutes:.0f}m")

    def group(label):
        return [v for s, v in rows if s["label"] == label]

    correct, almost, wrong = group("correct"), group("almost_right"), group("wrong")
    result = {
        "scenarios": len(rows),
        "correct": len(correct),
        "almost_right": len(almost),
        "wrong": len(wrong),
        "naive_accept_rate_on_bad": 1.0,
        "almost_right_detection_rate": round(
            sum(not v.accepted for v in almost) / len(almost), 4) if almost else 0.0,
        "wrong_detection_rate": round(
            sum(not v.accepted for v in wrong) / len(wrong), 4) if wrong else 0.0,
        "false_positive_rate_on_correct": round(
            sum(not v.accepted for v in correct) / len(correct), 4) if correct else 0.0,
        "mean_trust_correct": round(sum(v.trust for v in correct) / len(correct), 4),
        "mean_trust_almost_right": round(sum(v.trust for v in almost) / len(almost), 4),
        "mean_trust_wrong": round(sum(v.trust for v in wrong) / len(wrong), 4) if wrong else 0.0,
        "almost_right_rate_in_bench": almost_right_rate([v for _, v in rows]),
        "mean_debugging_tax_minutes_almost_right": round(
            sum(v.debugging_tax_minutes for v in almost) / len(almost), 2),
    }
    return result


def main() -> None:
    result = run_benchmark(verbose=True)
    print()
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
