# Node/edge contracts and verifier prompts

## Node definition (used in GRAPH_SPEC.md)

```yaml
- id: worker_retry_decorator
  kind: worker            # worker | verifier | merge | deterministic
  job: >
    Implement a retry decorator in src/retry.py with exponential backoff.
  reads:                  # inputs this node is allowed to depend on
    - task.description
    - src/**               # existing scope it may read for context
  writes:                 # exactly what this node may produce/touch
    - src/retry.py
  must_not_touch:
    - tests/**             # e.g. a worker implementing code shouldn't edit its own tests
  output_contract: >
    Return a short summary of what changed and why. The file on disk is the
    real output — the summary is for the merge/report step, not re-parsed.
  model: inherit           # inherit | a specific model override, only when confident it helps
```

Keep `job` narrow — one node, one job. If a job needs "and also," it's
probably two nodes.

## Edge definition

```yaml
- from: worker_retry_decorator
  to: verifier_retry_tests
  data: src/retry.py         # what actually moves across this edge
  type: sequential            # sequential | fan-out | fan-in | conditional | loop-back
```

Only add an edge if `to` genuinely reads what `from` produced. An edge that
only encodes "runs after" with no data dependency is an ordering note, not
a graph edge — fine to mention in prose, don't dress it up as an edge in
the spec.

## Deterministic edges

Anything a shell command can decide — tests, build, lint, type-check,
benchmark script exit code — is a deterministic edge, not an agent node.
Route it through `scripts/verify.py` (one criterion = one command). Never
ask an agent "did the tests pass?" when you can just run them.

## Verifier node prompt template

Use this shape for any node whose job is to check another node's output.
Verifiers are read-only: no `writes`, only a verdict.

```
You are a verifier, not the implementer. Do not fix anything — report.

Claim to check: {criterion text}
Evidence to inspect: {files / command output / diff}

Try to find a concrete reason this claim is FALSE or INCOMPLETE before
concluding it's true. Default to "not satisfied" if you're not sure.

Return JSON only:
{"criterion_id": "...", "satisfied": true|false, "evidence": "quote or
specific observation supporting the verdict", "confidence": 0.0-1.0}
```

For soft/subjective criteria (no shell command can decide them), run 3
independent verifiers with this prompt from separate contexts and require
≥2 agreeing `satisfied: true` with evidence before marking the criterion
passed. One dissenting verifier with concrete evidence of a gap is enough
to keep the criterion open for another round.

## Repair node prompt template

Round N+1 nodes are scoped to exactly what verify.py or the verifier panel
reported as failing — never a blanket redo of the whole task.

```
Round {N}. This criterion is still unmet: {criterion text}
Evidence from the gate: {output_tail from verdict.json, or verifier evidence}
Everything else already passed — do not touch files outside: {scope}

Fix only what's needed to satisfy this criterion. Do not re-implement
already-passing work.
```

## Merge/synthesis node prompt template

```
Inputs from N parallel workers: {list of worker outputs / file paths}
Combine into {single output}. Do not redo any worker's analysis — only
integrate, dedupe, and resolve conflicts between what they already produced.
If two workers disagree, state the disagreement rather than silently
picking one.
```
