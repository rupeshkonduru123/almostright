# Contributing to AlmostRight

Thank you for helping catch almost-right AI output.

## The most valuable contribution: paired scenarios

AlmostBench grows through *pairs*: a correct implementation and an
almost-right twin that passes the obvious tests and fails an edge case.
To propose a pair:

1. Add the family to `scripts/generate_scenarios.py` following the existing
   pattern: slug, function name, correct code, almost-right code, tiered
   tests (`obvious` cases both versions pass, `edge` cases only the correct
   version passes).
2. Run `python scripts/generate_scenarios.py` and update the asserted total.
3. Run the full check: `python -m unittest discover -s tests -v` and
   `python -m almostright bench`.
4. In your pull request, explain the real-world failure the pair represents
   and, where possible, cite evidence that practitioners hit it.

SQL and answer scenarios follow the same principle: plausible output with
one subtle defect.

## Ground rules

- **No invented numbers.** Survey claims need a source, a sample size, and
  a link. Benchmark claims need a reproducible command.
- **Deterministic and explainable.** Checks should say *why* output was
  flagged, in language a reviewer can act on in seconds.
- **False positives matter.** A change that flags correct output must say
  so explicitly and justify the trade-off.
- **No dependencies** without discussion. The framework is standard-library
  only by design.

## Development

```bash
python examples/demo.py
python -m unittest discover -s tests -v
python -m almostright bench
```

Python 3.9+. By contributing, you agree your contributions are licensed
under the MIT License.
