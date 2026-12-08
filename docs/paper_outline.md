# Paper outline — AlmostRight

Working title: *Almost Right, But Not Quite: Measuring and Catching the
Most Expensive Failure Mode of AI-Generated Code and Analytics Answers*

## Motivation (people-survey evidence)

- Stack Overflow Developer Survey 2025 (49,000+ developers): 66% cite
  “AI solutions that are almost right, but not quite” as a frustration;
  46% distrust AI accuracy; 45% find debugging AI-generated code more
  time-consuming.
- JetBrains Developer Ecosystem 2025 (24,534 developers): inconsistent
  AI code quality is the top concern.
- DORA 2025 (nearly 5,000 professionals): 30% little/no trust in
  AI-generated code; AI adoption associated with delivery instability
  absent control systems.

Gap: evaluation practice reports accuracy/pass-rate, which collapses
almost-right output into either “pass” (obvious tests) or “fail” (full
test suite) and never measures the category practitioners say costs them
the most time.

## Contribution

1. A taxonomy of almost-right failure across code, SQL, and analytics
   answers, grounded in practitioner-reported frustrations.
2. AlmostBench: a labelled benchmark (correct / almost-right / wrong)
   with paired scenarios differing by one subtle detail.
3. Two metrics: Almost-Right Rate (ARR) and Debugging Tax.
4. A deterministic, explainable verification framework and its measured
   detection / false-positive trade-off.
5. A model/prompt comparison showing ARR separates systems that accuracy
   ties.

## Method

- Tiered testing for code (obvious vs edge), schema-aware static analysis
  for SQL, evidence-grounding checks for answers.
- Trust scoring: weighted check pass rate minus severity penalties.
- Baselines: accept-everything, obvious-tests-only, full-test-suite-only.

## Experiments to run before submission

- AlmostBench is at 200 scenarios (80 correct / 100 almost-right / 20 wrong;
  100 code, 60 SQL, 40 answers). Report per-category detection and false
  positives, with labelling agreement for any contributed scenarios.
- Run 3+ models x 2+ prompting strategies on identical tasks; report ARR,
  Debugging Tax, and accuracy side by side.
- Ablation: static-only vs tiered-tests-only vs combined.
- Practitioner user survey (target first 100 responses): frequency of
  almost-right output, time lost, usefulness of verdict explanations.
  Report real N and % only.

## Target venues

Peer-reviewed software-engineering / AI venues and workshops first
(e.g. IEEE/ACM workshops on AI-assisted development, Springer journals on
software quality), then a journal extension with the user study.
