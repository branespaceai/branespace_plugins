# Frozen Memory feasibility tests

This directory is deliberately outside the current-production `tests/` tier.
Its four Gate-A tests and fixture are frozen feasibility evidence for the exact
Core proof recorded in `PROOF_CORE_BASELINE`; they are not a rolling
compatibility suite and are expected to reject later Core source trees.

The separate `acceptance/adr121-core-baseline.json` file is also byte-frozen.
It records the earlier `aa10c5d3e82f9c416affa5cc2777d14c63511bd7`
production proof and must not be repinned during candidate work. Neither
historical record satisfies the Sub-goal 4 release gate.

Run this tier only with its exact historical Core checkout:

```bash
BRANESPACE_CORE_ROOT=/path/to/historical/branespace \
  /path/to/branespace/.venv/bin/python -B scripts/verify_historical_gate_a.py
```
