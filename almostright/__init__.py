"""AlmostRight: verification for AI-generated code and analytics answers.

The problem this addresses is measured, not hypothetical: in the Stack
Overflow Developer Survey 2025 (49,000+ developers), 66% of developers cited
"AI solutions that are almost right, but not quite" as a frustration, and 46%
distrusted AI accuracy. AlmostRight treats that "almost right" zone as a
first-class category -- distinct from correct and from obviously wrong -- and
measures it.
"""

from .checker import Issue, Verdict, Verifier
from .scoring import almost_right_rate, debugging_tax, trust_score

__all__ = [
    "Issue",
    "Verdict",
    "Verifier",
    "almost_right_rate",
    "debugging_tax",
    "trust_score",
]

__version__ = "0.2.0"
