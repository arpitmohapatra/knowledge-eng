# graph-loop run report — {TASK_ONE_LINE}

Status: **{COMPLETE | INCOMPLETE}**{ — stopped: {stop_reason}, if incomplete}

## Criteria

| id | criterion | status | evidence |
|----|-----------|--------|----------|
| c1 | {text} | ✅ passed | `{command}` exit 0 — {output snippet} |
| c2 | {text} | ❌ failed | {verifier evidence or blocker} |

{N}/{TOTAL} criteria passed.

## Rounds

### Round 1
- Nodes run: {node ids}
- Newly passed: {criterion ids, or "none"}
- Notes: {failures, skipped nodes, repairs scoped}

### Round 2
...

## Skipped / out of scope

{anything explicitly left out per the approved scope, and why}

## Cost

- Rounds run: {N} / {max_rounds}
- Budget: {spent} / {budget or "unbounded"}

---
Honesty rule: no criterion above is marked passed without the evidence in
its row actually having been produced by a real command or a majority
verifier verdict with quoted evidence. If the loop stopped before all
criteria passed, that is stated plainly above, not implied away.
