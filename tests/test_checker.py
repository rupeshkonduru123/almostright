import unittest

from almostright import Verifier, almost_right_rate
from almostright.bench import run_benchmark


class CodeVerificationTests(unittest.TestCase):
    def setUp(self):
        self.v = Verifier()

    def test_correct_code_is_accepted(self):
        verdict = self.v.verify_code(
            "def average(xs):\n    return sum(xs)/len(xs) if xs else 0\n",
            "average",
            [{"args": [[2, 4]], "expected": 3.0, "tier": "obvious"},
             {"args": [[]], "expected": 0, "tier": "edge"}],
        )
        self.assertEqual(verdict.label, "correct")
        self.assertTrue(verdict.accepted)
        self.assertGreater(verdict.trust, 0.9)

    def test_almost_right_code_is_flagged(self):
        verdict = self.v.verify_code(
            "def average(xs):\n    return sum(xs)/len(xs)\n",
            "average",
            [{"args": [[2, 4]], "expected": 3.0, "tier": "obvious"},
             {"args": [[]], "expected": 0, "tier": "edge"}],
        )
        self.assertEqual(verdict.label, "almost_right")
        self.assertFalse(verdict.accepted)
        self.assertTrue(any(i.code == "edge_case_failure" for i in verdict.issues))

    def test_wrong_code_is_rejected(self):
        verdict = self.v.verify_code(
            "def add(a, b):\n    return a - b\n", "add",
            [{"args": [2, 3], "expected": 5, "tier": "obvious"}],
        )
        self.assertEqual(verdict.label, "wrong")

    def test_dangerous_code_never_runs(self):
        verdict = self.v.verify_code(
            "import os\ndef f():\n    return 1\n", "f",
            [{"args": [], "expected": 1, "tier": "obvious"}],
        )
        self.assertEqual(verdict.label, "wrong")
        self.assertTrue(any(i.code == "dangerous_import" for i in verdict.issues))

    def test_mutable_default_is_flagged(self):
        verdict = self.v.verify_code(
            "def collect(x, bucket=[]):\n    bucket.append(x)\n    return bucket\n",
            "collect",
            [{"args": [1], "expected": [1], "tier": "obvious"},
             {"args": [2], "expected": [2], "tier": "edge"}],
        )
        self.assertEqual(verdict.label, "almost_right")


class SqlVerificationTests(unittest.TestCase):
    schema = {
        "customers": ["id", "name", "region", "signup_date"],
        "orders": ["id", "customer_id", "amount", "order_date", "status"],
    }

    def setUp(self):
        self.v = Verifier()

    def test_correct_sql_is_accepted(self):
        verdict = self.v.verify_sql(
            "SELECT region, COUNT(id) AS customers FROM customers GROUP BY region",
            self.schema)
        self.assertEqual(verdict.label, "correct")

    def test_hallucinated_column_is_flagged(self):
        verdict = self.v.verify_sql("SELECT customer_name FROM customers", self.schema)
        self.assertEqual(verdict.label, "almost_right")
        self.assertTrue(any(i.code == "hallucinated_column" for i in verdict.issues))

    def test_join_without_condition_is_flagged(self):
        verdict = self.v.verify_sql(
            "SELECT customers.name, orders.amount FROM customers JOIN orders", self.schema)
        self.assertTrue(any(i.code == "join_without_condition" for i in verdict.issues))

    def test_delete_without_where_is_flagged(self):
        verdict = self.v.verify_sql("DELETE FROM orders", self.schema)
        self.assertTrue(any(i.code == "destructive_without_where" for i in verdict.issues))


class AnswerVerificationTests(unittest.TestCase):
    def setUp(self):
        self.v = Verifier()

    def test_supported_answer_is_accepted(self):
        verdict = self.v.verify_answer(
            "Revenue was 120 in March, up from 100 in February.",
            "Revenue: February 100, March 120.")
        self.assertEqual(verdict.label, "correct")

    def test_invented_number_is_flagged(self):
        verdict = self.v.verify_answer(
            "Revenue grew 35 percent to 120 in March.",
            "Revenue: February 100, March 120.")
        self.assertEqual(verdict.label, "almost_right")
        self.assertTrue(any(i.code == "unsupported_number" for i in verdict.issues))


class BenchmarkTests(unittest.TestCase):
    def test_benchmark_separates_labels(self):
        result = run_benchmark()
        self.assertEqual(result["scenarios"], 200)
        self.assertEqual(result["correct"], 80)
        self.assertEqual(result["almost_right"], 100)
        self.assertEqual(result["wrong"], 20)
        self.assertGreaterEqual(result["almost_right_detection_rate"], 0.9)
        self.assertEqual(result["false_positive_rate_on_correct"], 0.0)
        self.assertGreater(result["mean_trust_correct"], result["mean_trust_almost_right"])
        self.assertGreater(result["mean_trust_almost_right"], result["mean_trust_wrong"])

    def test_almost_right_rate(self):
        v = Verifier()
        verdicts = [
            v.verify_answer("Revenue was 120.", "Revenue: 120."),
            v.verify_answer("Revenue grew 35 percent to 120.", "Revenue: 120."),
        ]
        self.assertEqual(almost_right_rate(verdicts), 0.5)


if __name__ == "__main__":
    unittest.main()
