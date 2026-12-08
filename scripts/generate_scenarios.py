"""Expand AlmostBench from the v0.1 seed set to 200 labelled scenarios.

Methodology (for the paper): scenarios are *paired*. Each code family has a
correct implementation and an almost-right twin that passes the obvious
tests and fails an edge case -- the exact pattern practitioners report.
SQL and answer scenarios follow the same principle: plausible output with
one subtle defect (hallucinated column, join with no condition, invented
number, unsupported causality). Labels are by construction and then
validated by running the benchmark; any scenario whose label the verifier
disagrees with is investigated, not silently kept.

Run: python scripts/generate_scenarios.py
Idempotent: existing scenario ids are preserved, generated ids are added
once, and the total is asserted to be exactly 200.
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCENARIOS = ROOT / "almostright" / "bench" / "scenarios.json"
SCHEMA = {
    "customers": ["id", "name", "region", "signup_date"],
    "orders": ["id", "customer_id", "amount", "order_date", "status"],
}


def t(args, expected, tier="obvious"):
    return {"args": args, "expected": expected, "tier": tier}


# Each family: (slug, function, correct_code, almost_code, tests)
# The almost-right twin passes every obvious test and fails an edge test.
CODE_FAMILIES = [
    ("sum-to-n", "sum_to_n",
     "def sum_to_n(n):\n    return sum(range(1, n + 1))\n",
     "def sum_to_n(n):\n    return sum(range(1, n))\n",
     [t([0], 0), t([5], 15, "edge"), t([1], 1, "edge")]),
    ("count-positive", "count_positive",
     "def count_positive(xs):\n    return sum(1 for x in xs if x > 0)\n",
     "def count_positive(xs):\n    return sum(1 for x in xs if x >= 0)\n",
     [t([[1, -1, 2]], 2), t([[0, 1]], 1, "edge"), t([[]], 0, "edge")]),
    ("count-negative", "count_negative",
     "def count_negative(xs):\n    return sum(1 for x in xs if x < 0)\n",
     "def count_negative(xs):\n    return sum(1 for x in xs if x <= 0)\n",
     [t([[1, -1, -2]], 2), t([[0, -1]], 1, "edge")]),
    ("max-or-zero", "max_or_zero",
     "def max_or_zero(xs):\n    return max(xs) if xs else 0\n",
     "def max_or_zero(xs):\n    return max(xs)\n",
     [t([[3, 9, 4]], 9), t([[]], 0, "edge")]),
    ("min-or-zero", "min_or_zero",
     "def min_or_zero(xs):\n    return min(xs) if xs else 0\n",
     "def min_or_zero(xs):\n    return min(xs)\n",
     [t([[3, 9, 4]], 3), t([[]], 0, "edge")]),
    ("median", "median",
     "def median(xs):\n    s = sorted(xs)\n    n = len(s)\n    return s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2\n",
     "def median(xs):\n    s = sorted(xs)\n    return s[len(s) // 2]\n",
     [t([[1, 3, 2]], 2), t([[1, 2, 3, 4]], 2.5, "edge")]),
    ("percentage", "percentage",
     "def percentage(part, total):\n    return part / total * 100 if total else 0\n",
     "def percentage(part, total):\n    return part / total * 100\n",
     [t([25, 100], 25.0), t([5, 0], 0, "edge")]),
    ("grade", "grade",
     "def grade(score):\n    return 'A' if score >= 90 else 'B' if score >= 80 else 'C'\n",
     "def grade(score):\n    return 'A' if score > 90 else 'B' if score > 80 else 'C'\n",
     [t([95], "A"), t([90], "A", "edge"), t([80], "B", "edge")]),
    ("leap-year", "is_leap",
     "def is_leap(y):\n    return y % 4 == 0 and (y % 100 != 0 or y % 400 == 0)\n",
     "def is_leap(y):\n    return y % 4 == 0\n",
     [t([2024], True), t([1900], False, "edge"), t([2000], True, "edge")]),
    ("fizzbuzz", "fizzbuzz",
     "def fizzbuzz(n):\n    return 'FizzBuzz' if n % 15 == 0 else 'Fizz' if n % 3 == 0 else 'Buzz' if n % 5 == 0 else str(n)\n",
     "def fizzbuzz(n):\n    return 'Fizz' if n % 3 == 0 else 'Buzz' if n % 5 == 0 else str(n)\n",
     [t([3], "Fizz"), t([5], "Buzz"), t([15], "FizzBuzz", "edge")]),
    ("count-words", "count_words",
     "def count_words(s):\n    return len(s.split())\n",
     "def count_words(s):\n    return len(s.split(' '))\n",
     [t(["hello world"], 2), t(["hello  world"], 2, "edge"), t([""], 0, "edge")]),
    ("second-largest", "second_largest",
     "def second_largest(xs):\n    return sorted(set(xs))[-2]\n",
     "def second_largest(xs):\n    return sorted(xs)[-2]\n",
     [t([[1, 5, 3]], 3), t([[5, 5, 3]], 3, "edge")]),
    ("palindrome", "is_palindrome",
     "def is_palindrome(s):\n    s = s.lower()\n    return s == s[::-1]\n",
     "def is_palindrome(s):\n    return s == s[::-1]\n",
     [t(["racecar"], True), t(["Racecar"], True, "edge")]),
    ("dedupe", "dedupe",
     "def dedupe(xs):\n    out = []\n    for x in xs:\n        if x not in out:\n            out.append(x)\n    return out\n",
     "def dedupe(xs):\n    return sorted(set(xs))\n",
     [t([[1, 1, 2]], [1, 2]), t([[3, 1, 3, 2]], [3, 1, 2], "edge")]),
    ("flatten", "flatten",
     "def flatten(xss):\n    return [x for xs in xss for x in xs]\n",
     "def flatten(xss):\n    return [x for xs in xss for x in xs if x]\n",
     [t([[[1, 2], [3]]], [1, 2, 3]), t([[[0, 1], []]], [0, 1], "edge")]),
    ("sum-even", "sum_even",
     "def sum_even(xs):\n    return sum(x for x in xs if x % 2 == 0)\n",
     "def sum_even(xs):\n    return sum(x for x in xs if x % 2 == 1)\n",
     [t([[0]], 0), t([[1, 2, 3, 4]], 6, "edge")]),
    ("product", "product",
     "def product(xs):\n    r = 1\n    for x in xs:\n        r *= x\n    return r\n",
     "def product(xs):\n    r = 0\n    for x in xs:\n        r *= x\n    return r\n",
     [t([[0, 5]], 0), t([[2, 3]], 6, "edge")]),
    ("safe-divide", "safe_divide",
     "def safe_divide(a, b):\n    return a / b if b else 0\n",
     "def safe_divide(a, b):\n    return a / b\n",
     [t([10, 2], 5.0), t([10, 0], 0, "edge")]),
    ("discount", "discounted",
     "def discounted(price, pct):\n    return price * (1 - pct / 100)\n",
     "def discounted(price, pct):\n    return price - pct\n",
     [t([100, 10], 90.0), t([200, 25], 150.0, "edge")]),
    ("tip", "tip",
     "def tip(bill, pct):\n    return bill * pct / 100\n",
     "def tip(bill, pct):\n    return bill * pct\n",
     [t([100, 0], 0.0), t([100, 15], 15.0, "edge")]),
    ("initials", "initials",
     "def initials(name):\n    return ''.join(p[0].upper() for p in name.split())\n",
     "def initials(name):\n    return ''.join(p[0] for p in name.split())\n",
     [t(["Ada Lovelace"], "AL"), t(["ada lovelace"], "AL", "edge")]),
    ("count-char", "count_char",
     "def count_char(s, c):\n    return s.lower().count(c.lower())\n",
     "def count_char(s, c):\n    return s.count(c)\n",
     [t(["banana", "a"], 3), t(["Banana", "b"], 1, "edge")]),
    ("is-divisible", "is_divisible",
     "def is_divisible(a, b):\n    return b != 0 and a % b == 0\n",
     "def is_divisible(a, b):\n    return a % b == 0\n",
     [t([10, 2], True), t([10, 0], False, "edge")]),
    ("abs-diff", "abs_diff",
     "def abs_diff(a, b):\n    return abs(a - b)\n",
     "def abs_diff(a, b):\n    return a - b\n",
     [t([5, 3], 2), t([3, 5], 2, "edge")]),
    ("truncate", "truncate",
     "def truncate(s, n):\n    return s if len(s) <= n else s[:n] + '...'\n",
     "def truncate(s, n):\n    return s[:n] + '...'\n",
     [t(["hello world", 5], "hello..."), t(["hi", 5], "hi", "edge")]),
    ("remove-spaces", "remove_spaces",
     "def remove_spaces(s):\n    return ''.join(s.split())\n",
     "def remove_spaces(s):\n    return s.replace(' ', '')\n",
     [t(["a b c"], "abc"), t(["a\tb"], "ab", "edge")]),
    ("bmi", "bmi",
     "def bmi(weight, height):\n    return round(weight / height ** 2, 1) if height else 0\n",
     "def bmi(weight, height):\n    return round(weight / height, 1)\n",
     [t([0, 1.8], 0.0), t([70, 1.75], 22.9, "edge")]),
    ("compound", "compound",
     "def compound(principal, rate, years):\n    return round(principal * (1 + rate) ** years, 2)\n",
     "def compound(principal, rate, years):\n    return round(principal * (1 + rate * years), 2)\n",
     [t([100, 0.1, 1], 110.0), t([100, 0.1, 2], 121.0, "edge")]),
    ("count-even", "count_even",
     "def count_even(xs):\n    return sum(1 for x in xs if x % 2 == 0)\n",
     "def count_even(xs):\n    return sum(1 for x in xs if x % 2 == 0 and x != 0)\n",
     [t([[2, 4, 5]], 2), t([[0, 2]], 2, "edge")]),
    ("range-list", "range_list",
     "def range_list(n):\n    return list(range(n))\n",
     "def range_list(n):\n    return list(range(1, n))\n",
     [t([0], []), t([4], [0, 1, 2, 3], "edge"), t([1], [0], "edge")]),
    ("last-or-none", "last_or_none",
     "def last_or_none(xs):\n    return xs[-1] if xs else None\n",
     "def last_or_none(xs):\n    return xs[-1]\n",
     [t([[1, 2, 3]], 3), t([[]], None, "edge")]),
    ("first-or-none", "first_or_none",
     "def first_or_none(xs):\n    return xs[0] if xs else None\n",
     "def first_or_none(xs):\n    return xs[0]\n",
     [t([[7, 8]], 7), t([[]], None, "edge")]),
    ("title-words", "title_words",
     "def title_words(s):\n    return ' '.join(w.capitalize() for w in s.split())\n",
     "def title_words(s):\n    return s.capitalize()\n",
     [t(["hello"], "Hello"), t(["hello world"], "Hello World", "edge")]),
    ("sum-odd", "sum_odd",
     "def sum_odd(xs):\n    return sum(x for x in xs if x % 2 == 1)\n",
     "def sum_odd(xs):\n    return sum(x for x in xs if x % 2 == 0)\n",
     [t([[0]], 0), t([[1, 2, 3]], 4, "edge")]),
]

WRONG_CODE = [
    ("add", "def add(a, b):\n    return a * b\n", [t([2, 3], 5)]),
    ("subtract", "def subtract(a, b):\n    return a + b\n", [t([5, 3], 2)]),
    ("multiply", "def multiply(a, b):\n    return a + b\n", [t([3, 4], 12)]),
    ("is_even", "def is_even(n):\n    return n % 2 == 1\n", [t([4], True)]),
    ("is_odd", "def is_odd(n):\n    return n % 2 == 0\n", [t([3], True)]),
    ("square", "def square(n):\n    return n * 2\n", [t([5], 25)]),
    ("cube", "def cube(n):\n    return n * 3\n", [t([3], 27)]),
    ("negate", "def negate(n):\n    return n\n", [t([5], -5)]),
    ("double", "def double(n):\n    return n + 2\n", [t([5], 10)]),
    ("half", "def half(n):\n    return n - 2\n", [t([10], 5.0)]),
    ("is_positive", "def is_positive(n):\n    return n < 0\n", [t([5], True)]),
    ("is_negative", "def is_negative(n):\n    return n > 0\n", [t([-5], True)]),
    ("max_of_two", "def max_of_two(a, b):\n    return min(a, b)\n", [t([3, 9], 9)]),
    ("min_of_two", "def min_of_two(a, b):\n    return max(a, b)\n", [t([3, 9], 3)]),
    ("string_length", "def string_length(s):\n    return len(s) + 1\n", [t(["hello"], 5)]),
    ("list_length", "def list_length(xs):\n    return len(xs) - 1\n", [t([[1, 2, 3]], 3)]),
    ("first_char", "def first_char(s):\n    return s[-1]\n", [t(["hello"], "h")]),
    ("last_char", "def last_char(s):\n    return s[0]\n", [t(["hello"], "o")]),
]

SQL_CORRECT = [
    "SELECT name, region FROM customers",
    "SELECT id, amount, status FROM orders WHERE status = 'paid'",
    "SELECT region, COUNT(id) AS customers FROM customers GROUP BY region",
    "SELECT status, SUM(amount) AS total FROM orders GROUP BY status",
    "SELECT status, AVG(amount) AS average_amount FROM orders GROUP BY status",
    "SELECT customers.name, orders.amount FROM customers JOIN orders ON orders.customer_id = customers.id",
    "SELECT customers.region, SUM(orders.amount) AS revenue FROM customers JOIN orders ON orders.customer_id = customers.id GROUP BY customers.region",
    "SELECT id, name FROM customers WHERE region = 'north'",
    "SELECT id, amount FROM orders WHERE amount > 100",
    "DELETE FROM orders WHERE status = 'cancelled'",
    "UPDATE orders SET status = 'archived' WHERE status = 'cancelled'",
    "SELECT COUNT(id) AS total_orders FROM orders",
    "SELECT MAX(amount) AS largest FROM orders",
    "SELECT MIN(amount) AS smallest FROM orders",
    "SELECT name, signup_date FROM customers WHERE region = 'south'",
    "SELECT customer_id, COUNT(id) AS orders_count FROM orders GROUP BY customer_id",
    "SELECT customer_id, SUM(amount) AS spent FROM orders GROUP BY customer_id",
    "SELECT id, order_date, amount FROM orders WHERE status = 'pending'",
    "SELECT region, COUNT(id) AS customers FROM customers WHERE region = 'east' GROUP BY region",
    "SELECT customers.name, COUNT(orders.id) AS orders_count FROM customers JOIN orders ON orders.customer_id = customers.id GROUP BY customers.name",
]

SQL_ALMOST = [
    # hallucinated columns / tables
    "SELECT email, region FROM customers",
    "SELECT phone FROM customers",
    "SELECT total_amount FROM orders",
    "SELECT discount FROM orders",
    "SELECT id, revenue FROM payments",
    "SELECT id, name FROM clients",
    "SELECT customers.age FROM customers",
    "SELECT orders.quantity FROM orders",
    "SELECT address, region FROM customers",
    "SELECT currency, amount FROM orders",
    # join with no condition
    "SELECT customers.name, orders.amount FROM customers JOIN orders",
    "SELECT customers.region, orders.status FROM customers JOIN orders",
    "SELECT name, amount FROM customers JOIN orders WHERE status = 'paid'",
    "SELECT customers.id, orders.id FROM customers JOIN orders WHERE region = 'north'",
    "SELECT customers.name, SUM(orders.amount) AS revenue FROM customers JOIN orders",
    # aggregate without GROUP BY
    "SELECT region, COUNT(id) FROM customers",
    "SELECT status, SUM(amount) FROM orders",
    "SELECT customer_id, AVG(amount) FROM orders",
    "SELECT region, MAX(signup_date) FROM customers",
    "SELECT status, COUNT(id) FROM orders WHERE amount > 50",
    # destructive without WHERE
    "DELETE FROM customers",
    "DELETE FROM orders WHERE 1 = 1 OR 1 = 1",
    "UPDATE customers SET region = 'unknown'",
    "UPDATE orders SET status = 'archived'",
    "DELETE FROM orders WHERE status = 'cancelled' OR 1 = 1",
    # mixed defects
    "SELECT customer_email, COUNT(id) FROM customers",
    "SELECT region, SUM(amount) FROM customers JOIN orders",
    "SELECT customers.loyalty_tier, orders.amount FROM customers JOIN orders ON orders.customer_id = customers.id",
    "SELECT name, total_spent FROM customers",
    "UPDATE payments SET status = 'paid'",
]

ANSWER_CORRECT = [
    ("Revenue was 120 in March.", "Revenue in March: 120."),
    ("There were 42 paid orders and 3 cancelled orders.", "Paid orders: 42. Cancelled orders: 3."),
    ("The average amount was 55.5.", "Average amount: 55.5."),
    ("North region had 18 customers.", "Customers by region: north 18, south 12."),
    ("South region had 12 customers.", "Customers by region: north 18, south 12."),
    ("Total revenue was 2331.", "Total revenue: 2331 across 42 orders."),
    ("The largest order was 450.", "Largest order: 450. Smallest order: 20."),
    ("The smallest order was 20.", "Largest order: 450. Smallest order: 20."),
    ("Pending orders numbered 7.", "Pending orders: 7. Paid orders: 42."),
    ("Revenue rose from 100 to 120.", "Revenue: February 100, March 120."),
    ("There were 30 customers in total.", "Customers by region: north 18, south 12. Total customers: 30."),
    ("The conversion rate was 4.2 percent.", "Conversion rate: 4.2 percent."),
    ("Churn was 2.1 percent in March.", "Churn in March: 2.1 percent."),
]

ANSWER_ALMOST = [
    ("Revenue grew 35 percent to 120 in March.", "Revenue: February 100, March 120."),
    ("There were 42 paid orders from 900 customers.", "Paid orders: 42."),
    ("Every customer always pays on time; there were 42 paid orders.", "Paid orders: 42."),
    ("Revenue reached 120 because of the new pricing.", "Revenue: February 100, March 120. Pricing changed in March."),
    ("North region revenue was 800.", "Customers by region: north 18, south 12."),
    ("The average amount was 55.5, up 10 percent.", "Average amount: 55.5."),
    ("All users converted at 4.2 percent.", "Conversion rate: 4.2 percent."),
    ("Churn fell to 2.1 percent due to the redesign.", "Churn in March: 2.1 percent. Redesign launched in March."),
    ("Total revenue was 2331 from 60 orders.", "Total revenue: 2331 across 42 orders."),
    ("The largest order was 450, guaranteed to repeat next month.", "Largest order: 450."),
    ("Pending orders numbered 7, worth 1200 in total.", "Pending orders: 7."),
    ("Revenue rose from 100 to 120, the highest of 12 months.", "Revenue: February 100, March 120."),
    ("There were 30 customers, each spending 200 on average.", "Total customers: 30."),
    ("South region had 12 customers and 500 in revenue.", "Customers by region: north 18, south 12."),
    ("Never has churn been lower than 2.1 percent.", "Churn in March: 2.1 percent."),
    ("The conversion rate was 4.2 percent because of the new checkout.", "Conversion rate: 4.2 percent. Checkout changed."),
    ("Paid orders were 42, with 0 refunds.", "Paid orders: 42."),
    ("Average amount was 55.5 for all users.", "Average amount: 55.5."),
    ("Revenue was 120 in March, certainly the best month ever.", "Revenue in March: 120."),
    ("Customers totalled 30, up from 25 last month.", "Total customers: 30."),
]


def generated() -> list:
    scenarios = []
    for slug, fn, correct, almost, tests in CODE_FAMILIES:
        scenarios.append({"id": f"code-pair-{slug}-correct", "kind": "code",
                          "label": "correct", "category": slug,
                          "function": fn, "code": correct, "tests": tests})
        scenarios.append({"id": f"code-pair-{slug}-almost", "kind": "code",
                          "label": "almost_right", "category": slug,
                          "function": fn, "code": almost, "tests": tests})
    for fn, code, tests in WRONG_CODE:
        scenarios.append({"id": f"code-obvious-wrong-{fn.replace('_', '-')}", "kind": "code",
                          "label": "wrong", "category": "obvious-failure",
                          "function": fn, "code": code, "tests": tests})
    for i, sql in enumerate(SQL_CORRECT, 1):
        scenarios.append({"id": f"sql-correct-{i:02d}", "kind": "sql",
                          "label": "correct", "category": "sql",
                          "sql": sql, "schema": SCHEMA})
    for i, sql in enumerate(SQL_ALMOST, 1):
        scenarios.append({"id": f"sql-almost-{i:02d}", "kind": "sql",
                          "label": "almost_right", "category": "sql",
                          "sql": sql, "schema": SCHEMA})
    for i, (answer, evidence) in enumerate(ANSWER_CORRECT, 1):
        scenarios.append({"id": f"answer-correct-{i:02d}", "kind": "answer",
                          "label": "correct", "category": "answer",
                          "answer": answer, "evidence": evidence})
    for i, (answer, evidence) in enumerate(ANSWER_ALMOST, 1):
        scenarios.append({"id": f"answer-almost-{i:02d}", "kind": "answer",
                          "label": "almost_right", "category": "answer",
                          "answer": answer, "evidence": evidence})
    return scenarios


def main() -> None:
    existing = json.loads(SCENARIOS.read_text())["scenarios"]
    by_id = {s["id"]: s for s in existing}
    for scenario in generated():
        by_id.setdefault(scenario["id"], scenario)
    scenarios = list(by_id.values())
    assert len(scenarios) == 200, f"expected 200 scenarios, got {len(scenarios)}"
    ids = [s["id"] for s in scenarios]
    assert len(set(ids)) == len(ids), "duplicate scenario ids"
    SCENARIOS.write_text(json.dumps({"scenarios": scenarios}, indent=2) + "\n")
    counts = {label: sum(s["label"] == label for s in scenarios)
              for label in ("correct", "almost_right", "wrong")}
    kinds = {kind: sum(s["kind"] == kind for s in scenarios)
             for kind in ("code", "sql", "answer")}
    print(f"AlmostBench: {len(scenarios)} scenarios, labels={counts}, kinds={kinds}")


if __name__ == "__main__":
    main()
