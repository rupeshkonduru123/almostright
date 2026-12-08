# Changelog

All notable changes to AlmostRight are documented here.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and versions follow [Semantic Versioning](https://semver.org/).

## [0.2.0] - 2026-12-08

### Added
- AlmostBench expanded to 200 labelled scenarios (80 correct,
  100 almost-right, 20 wrong; 100 code, 60 SQL, 40 analytics answers).
- Paired correct/almost-right code scenarios: twins that pass obvious
  tests and fail edge cases.
- `scripts/generate_scenarios.py`: reproducible benchmark generation.
- Professional repository files: CI workflow, contributing guide,
  citation metadata, issue templates.

### Results
- Almost-right detection rate 1.000, wrong detection rate 1.000,
  false-positive rate on correct outputs 0.000.
- Mean trust: correct 1.000, almost-right 0.579, wrong 0.033.

## [0.1.0] - 2026-12-08

### Added
- Verification framework for AI-generated code, SQL, and analytics answers.
- Almost-Right Rate and Debugging Tax metrics.
- AlmostBench v0.1 with 31 labelled scenarios.
- Paper outline grounded in large-population practitioner surveys
  (Stack Overflow 2025, JetBrains 2025, DORA 2025).
