"""Command-line interface: python -m almostright {bench,demo}"""

from __future__ import annotations

import sys

from .bench import main as bench_main
from .checker import Verifier


def demo() -> None:
    verifier = Verifier()
    print("1) AI-generated code that looks right:")
    code = "def average(xs):\n    return sum(xs) / len(xs)\n"
    print(code)
    verdict = verifier.verify_code(code, "average", [
        {"args": [[2, 4]], "expected": 3.0, "tier": "obvious"},
        {"args": [[]], "expected": 0, "tier": "edge"},
    ])
    print(f"   verdict={verdict.label} trust={verdict.trust} "
          f"debugging_tax={verdict.debugging_tax_minutes:.0f} min")
    for issue in verdict.issues:
        print(f"   - {issue.message}")
    print(f"   {verdict.explanation}\n")

    print("2) AI-generated SQL that looks right:")
    sql = "SELECT customers.name, orders.amount FROM customers JOIN orders"
    print(f"   {sql}")
    verdict = verifier.verify_sql(sql, {
        "customers": ["id", "name", "region"],
        "orders": ["id", "customer_id", "amount", "status"],
    })
    print(f"   verdict={verdict.label} trust={verdict.trust}")
    for issue in verdict.issues:
        print(f"   - {issue.message}")
    print(f"   {verdict.explanation}")


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    command = argv[0] if argv else "demo"
    if command == "bench":
        bench_main()
    elif command == "demo":
        demo()
    else:
        print("usage: python -m almostright {bench,demo}")
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
