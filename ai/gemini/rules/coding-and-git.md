---
trigger: model_decision
description: Simplicity-first, surgical-change, and goal-driven software engineering guidelines for writing, refactoring, or testing code. Activate before implementing code changes, adding files, or writing tests.
---

# Coding Guidelines (Simplicity, Surgical Changes, Goal-Driven)

Before implementing non-trivial code, state in one short block your assumptions, any competing interpretation, and any simpler approach. Before adding a new file or more than `~100` lines, list the files to add with rough line counts (and count + reason for any copies).

## 1. Simplicity First

Minimum code that solves the problem, simple enough for the user to read in full:

- No unrequested features, flags, or configurability.
- Validate only at real boundaries (user input, external files, network/MCP APIs), not impossible internal states.
- Never swallow errors with broad `except Exception:`, bare `except:`, silent fallback defaults, or dropped error messages.
- No premature abstraction (single-use wrappers, base classes, registries, or config layers for nonexistent variants). Sharing a helper imported by two scripts is good; copying a function, block or script is not (except a hash-verified frozen copy required for reproducibility).
- Search for an established library in the project's environment before hand-writing general machinery (parsers, retry loops, CLI/API clients, optimizers), unless provenance depends on existing custom code.
- Write tests that fail without your change (or guard behavior the task explicitly freezes), extending existing test suites rather than mocking everything.
- **Research-code exception**: evaluation guards, cohort/denominator checks, provenance receipts, frozen-input SHA-256 checks, and comparison baselines are essential scientific rigor, never "code bloat".

## 2. Surgical Changes

- Every modified line must trace directly to the user's request; leave unrelated code, comments and formatting alone (mention unrelated dead code rather than deleting it unasked).
- Delete functions/imports your own change made unused; leave no backwards-compatibility shims or dead aliases.
- In an existing project Git repository (not scratch/inbox one-off folders), run `~/dot/bin/anti-slop-py` (or `/opt/homebrew/bin/ruff check --isolated` outside Git) and fix findings on your changed lines before claiming completion.

## 3. Goal-Driven Execution

- Convert requests into concrete checks (`"fix bug"` -> minimal reproduction test passes; multi-step pipeline -> brief plan with an explicit verification command per step) and loop until verified on the actual output.
