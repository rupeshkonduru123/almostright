"""Core verification logic.

Three kinds of AI output are verified:

1. Code   -- static AST checks plus tiered tests (obvious vs edge cases).
             Passing the obvious tests but failing the edge cases is the
             operational definition of "almost right" for code.
2. SQL    -- schema-aware checks: hallucinated tables/columns, joins with
             no condition, aggregates without GROUP BY, destructive
             statements with no WHERE. These queries look plausible and
             often run -- and quietly return the wrong answer.
3. Answer -- evidence checks: numbers or absolute claims in an analytics
             answer that do not appear in the supplied evidence.

Every check returns a Verdict with a label (correct / almost_right / wrong),
a trust score in [0, 1], the issues found, and a plain-English explanation
a human reviewer can act on in seconds. That explanation is the product:
it converts an 18-minute debugging hunt into a 30-second review.
"""

from __future__ import annotations

import ast
import json
import re
import subprocess
import sys
from dataclasses import dataclass, field

from .scoring import debugging_tax, trust_score

_DANGEROUS_IMPORTS = {"os", "sys", "subprocess", "socket", "shutil", "pathlib", "requests"}
_DANGEROUS_CALLS = {"eval", "exec", "open", "__import__", "compile", "input"}
_SEVERITY_PENALTY = {"high": 0.25, "medium": 0.12, "low": 0.04}


@dataclass
class Issue:
    code: str
    severity: str  # high | medium | low
    message: str


@dataclass
class Verdict:
    label: str  # correct | almost_right | wrong
    trust: float
    issues: list = field(default_factory=list)
    explanation: str = ""
    checks_passed: int = 0
    checks_total: int = 0

    @property
    def accepted(self) -> bool:
        """Would a reviewer accept this output without changes?"""
        return self.label == "correct"

    @property
    def debugging_tax_minutes(self) -> float:
        return debugging_tax(self)

    def to_dict(self) -> dict:
        return {
            "label": self.label,
            "trust": self.trust,
            "accepted": self.accepted,
            "debugging_tax_minutes": self.debugging_tax_minutes,
            "checks_passed": self.checks_passed,
            "checks_total": self.checks_total,
            "issues": [vars(i) for i in self.issues],
            "explanation": self.explanation,
        }


class Verifier:
    """Verify AI-generated code, SQL, and analytics answers."""

    # ------------------------------------------------------------------ code
    def verify_code(self, code: str, function: str, tests: list) -> Verdict:
        """Verify a generated function against tiered tests.

        tests: [{"args": [...], "expected": ..., "tier": "obvious"|"edge"}]
        """
        issues = self._static_code_issues(code)
        if any(i.code in ("syntax_error", "dangerous_import", "dangerous_call") for i in issues):
            return self._verdict("wrong", 0.0, issues, 0, len(tests),
                                 "Rejected before running: the code is unsafe or does not parse.")

        results = self._run_tests(code, function, tests)
        obvious = [r for r in results if r["tier"] == "obvious"]
        edge = [r for r in results if r["tier"] == "edge"]
        obvious_pass = sum(r["passed"] for r in obvious)
        edge_pass = sum(r["passed"] for r in edge)
        passed = obvious_pass + edge_pass

        for r in results:
            if not r["passed"]:
                issues.append(Issue(
                    "edge_case_failure" if r["tier"] == "edge" else "test_failure",
                    "high" if r["tier"] == "edge" else "high",
                    f"{function}{tuple(r['args'])} returned {r['actual']!r}, expected {r['expected']!r} "
                    f"({r['tier']} case).",
                ))

        # Weighted pass rate: edge cases count double. Almost-right code is
        # defined by passing the obvious and failing the edge.
        weighted_total = len(obvious) + 2 * len(edge)
        weighted_pass = obvious_pass + 2 * edge_pass
        pass_rate = weighted_pass / weighted_total if weighted_total else 0.0
        penalties = sum(_SEVERITY_PENALTY[i.severity] for i in issues
                        if not i.code.endswith("_failure"))
        trust = trust_score(pass_rate, penalties)

        if obvious and obvious_pass == 0:
            label, why = "wrong", "Fails even the obvious cases. Reject and regenerate."
        elif edge and edge_pass < len(edge):
            label, why = ("almost_right",
                          "Passes the obvious cases but fails edge cases -- the classic "
                          "'almost right, but not quite' pattern. Fix the listed cases before accepting.")
        elif issues:
            label, why = ("almost_right",
                          "Behaviour looks right, but static checks found risks worth fixing first.")
        else:
            label, why = "correct", "Passes obvious and edge cases with no static issues."
        return self._verdict(label, trust, issues, passed, len(tests), why)

    def _static_code_issues(self, code: str) -> list:
        issues = []
        try:
            tree = ast.parse(code)
        except SyntaxError as exc:
            return [Issue("syntax_error", "high", f"Syntax error: {exc.msg} (line {exc.lineno}).")]
        for node in ast.walk(tree):
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                names = [a.name.split(".")[0] for a in node.names] if isinstance(node, ast.Import) \
                    else [(node.module or "").split(".")[0]]
                for name in names:
                    if name in _DANGEROUS_IMPORTS:
                        issues.append(Issue("dangerous_import", "high",
                                            f"Imports {name!r}, which generated code should not need."))
            elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                if node.func.id in _DANGEROUS_CALLS:
                    issues.append(Issue("dangerous_call", "high",
                                        f"Calls {node.func.id}(), which is unsafe in generated code."))
            elif isinstance(node, ast.FunctionDef):
                for default in node.args.defaults:
                    if isinstance(default, (ast.List, ast.Dict, ast.Set)):
                        issues.append(Issue("mutable_default", "medium",
                                            f"{node.name}() uses a mutable default argument; "
                                            "state will leak between calls."))
            elif isinstance(node, ast.ExceptHandler) and node.type is None:
                issues.append(Issue("bare_except", "medium",
                                    "Bare 'except:' hides real errors, including the bug you are looking for."))
            elif isinstance(node, ast.Compare):
                for op, comp in zip(node.ops, node.comparators):
                    if isinstance(op, (ast.Eq, ast.NotEq)) and isinstance(comp, ast.Constant) and comp.value is None:
                        issues.append(Issue("none_comparison", "low",
                                            "Compares to None with ==/!= instead of 'is'/'is not'."))
        return issues

    def _run_tests(self, code: str, function: str, tests: list) -> list:
        """Run tiered tests in a short-lived subprocess (never in-process)."""
        payload = json.dumps({"code": code, "function": function, "tests": tests})
        runner = (
            "import json,sys\n"
            "data=json.load(sys.stdin)\n"
            "ns={'__builtins__':{'len':len,'range':range,'sum':sum,'min':min,'max':max,'all':all,'any':any,'bool':bool,"
            "'abs':abs,'sorted':sorted,'enumerate':enumerate,'zip':zip,'round':round,"
            "'int':int,'float':float,'str':str,'list':list,'dict':dict,'set':set,'tuple':tuple}}\n"
            "exec(data['code'],ns)\n"
            "fn=ns[data['function']]\n"
            "out=[]\n"
            "for t in data['tests']:\n"
            "    try:\n"
            "        actual=fn(*t['args'])\n"
            "        out.append({'passed':actual==t['expected'],'actual':actual})\n"
            "    except Exception as e:\n"
            "        out.append({'passed':False,'actual':type(e).__name__+': '+str(e)})\n"
            "print(json.dumps(out,default=str))\n"
        )
        try:
            proc = subprocess.run([sys.executable, "-c", runner], input=payload,
                                  capture_output=True, text=True, timeout=5)
            raw = json.loads(proc.stdout.strip().splitlines()[-1])
        except Exception as exc:  # timeout, crash, unparseable output
            raw = [{"passed": False, "actual": f"runner error: {exc}"} for _ in tests]
        return [{**t, **r} for t, r in zip(tests, raw)]

    # ------------------------------------------------------------------- SQL
    def verify_sql(self, sql: str, schema: dict) -> Verdict:
        """Verify generated SQL against a known schema.

        schema: {"table": ["column", ...], ...}
        """
        issues = []
        text = " " + re.sub(r"\s+", " ", sql.strip().rstrip(";").lower()) + " "
        tables = {t.lower(): [c.lower() for c in cols] for t, cols in schema.items()}
        all_columns = {c for cols in tables.values() for c in cols}

        referenced = re.findall(r"\b(?:from|join|into|update)\s+([a-z_][a-z0-9_]*)", text)
        for table in referenced:
            if table not in tables:
                issues.append(Issue("hallucinated_table", "high",
                                    f"Table {table!r} does not exist in the schema."))
        for table, column in re.findall(r"\b([a-z_][a-z0-9_]*)\.([a-z_][a-z0-9_]*)\b", text):
            if table in tables and column not in tables[table]:
                issues.append(Issue("hallucinated_column", "high",
                                    f"Column {table}.{column} does not exist; "
                                    f"{table} has {', '.join(tables[table])}."))
        # Bare column names in the SELECT list that exist nowhere.
        select_match = re.search(r"\bselect\b(.*?)\bfrom\b", text)
        if select_match:
            for token in re.findall(r"[a-z_][a-z0-9_]*", select_match.group(1)):
                if token in ("distinct", "as", "count", "sum", "avg", "min", "max"):
                    continue
                if token not in all_columns and token not in tables:
                    # Aliases defined with AS are fine.
                    if re.search(rf"\bas\s+{token}\b", select_match.group(1)):
                        continue
                    issues.append(Issue("hallucinated_column", "high",
                                        f"Selected column {token!r} does not exist in any table."))
            if "*" in select_match.group(1):
                issues.append(Issue("select_star", "low",
                                    "SELECT * hides which columns the answer actually uses."))

        if re.search(r"\bjoin\b", text) and not re.search(r"\bjoin\b[^;]*\bon\b", text):
            issues.append(Issue("join_without_condition", "high",
                                "JOIN with no ON condition produces a cartesian product: "
                                "the query runs and quietly returns inflated numbers."))
        has_aggregate = bool(re.search(r"\b(count|sum|avg|min|max)\s*\(", text))
        if has_aggregate and select_match and "," in select_match.group(1) \
                and not re.search(r"\bgroup\s+by\b", text):
            issues.append(Issue("aggregate_without_group_by", "high",
                                "Mixes aggregate and plain columns with no GROUP BY; "
                                "the plain column value will be arbitrary."))
        if re.search(r"\b(delete|update)\b", text) and not re.search(r"\bwhere\b", text):
            issues.append(Issue("destructive_without_where", "high",
                                "DELETE/UPDATE with no WHERE affects every row."))
        if re.search(r"\bwhere\b[^;]*\bor\s+1\s*=\s*1\b", text):
            issues.append(Issue("tautology_filter", "medium",
                                "Filter contains OR 1=1, which disables the filter."))

        checks_total = 6
        checks_passed = max(0, checks_total - len({i.code for i in issues}))
        penalties = sum(_SEVERITY_PENALTY[i.severity] for i in issues)
        trust = trust_score(1.0, penalties)
        if any(i.severity == "high" for i in issues):
            label, why = ("almost_right",
                          "The query looks plausible but would return wrong or dangerous "
                          "results. Fix the listed issues before running it.")
        elif issues:
            label, why = "almost_right", "Mostly sound, with risks worth fixing first."
        else:
            label, why = "correct", "Schema, joins, aggregation, and filters all check out."
        return self._verdict(label, trust, issues, checks_passed, checks_total, why)

    # ---------------------------------------------------------------- answer
    def verify_answer(self, answer: str, evidence: str) -> Verdict:
        """Verify an analytics answer against its evidence text."""
        issues = []
        evidence_numbers = set(re.findall(r"\d+(?:\.\d+)?", evidence.replace(",", "")))
        for number in re.findall(r"\d+(?:\.\d+)?", answer.replace(",", "")):
            if number not in evidence_numbers:
                issues.append(Issue("unsupported_number", "high",
                                    f"Number {number} appears in the answer but not in the evidence."))
        for phrase in ("always", "never", "guaranteed", "certainly", "every customer", "all users"):
            if phrase in answer.lower() and phrase not in evidence.lower():
                issues.append(Issue("unsupported_absolute", "medium",
                                    f"Absolute claim {phrase!r} is not supported by the evidence."))
        if re.search(r"\b(caused|because of|due to)\b", answer.lower()) \
                and not re.search(r"\b(caused|because of|due to|experiment|a/b test)\b", evidence.lower()):
            issues.append(Issue("unsupported_causality", "medium",
                                "Answer claims causality, but the evidence only shows association."))

        checks_total = 3
        checks_passed = max(0, checks_total - len({i.code for i in issues}))
        penalties = sum(_SEVERITY_PENALTY[i.severity] for i in issues)
        trust = trust_score(1.0, penalties)
        if any(i.severity == "high" for i in issues):
            label, why = ("almost_right",
                          "The answer reads well but contains numbers the evidence does not support.")
        elif issues:
            label, why = "almost_right", "Mostly supported, with claims that overreach the evidence."
        else:
            label, why = "correct", "Every number and claim is supported by the evidence."
        return self._verdict(label, trust, issues, checks_passed, checks_total, why)

    # ----------------------------------------------------------------- misc
    @staticmethod
    def _verdict(label, trust, issues, passed, total, why) -> Verdict:
        return Verdict(label=label, trust=trust, issues=issues, explanation=why,
                       checks_passed=passed, checks_total=total)
