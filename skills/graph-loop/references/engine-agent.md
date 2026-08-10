# Portable engine: subagent fan-out without a workflow runtime

Default engine. Works in any agent host that can spawn subagents (Claude
Code's Agent tool, or an equivalent in other clients). If the host has
*no* subagent-spawn capability at all, fall back to strict sequential
execution in the main context — same phases, one node at a time, no
fan-out. Say so in the run report rather than silently degrading.

## Fan-out (pattern 5)

To run independent nodes in parallel, issue all the spawn calls **in one
response** — one call per node. Sequential calls (call, wait, call again)
run sequentially even if nothing "waits" between them; the parallelism
comes entirely from batching the calls together. Concrete shape for 3
worker nodes:

```
[spawn node A] [spawn node B] [spawn node C]   <- all in the same turn
```

Not:
```
[spawn node A] -> wait for result -> [spawn node B] -> wait -> [spawn node C]
```

In Claude Code specifically, use the Agent tool with `subagent_type:
"general-purpose"` unless a node is read-only (pure investigation, no
writes) — then a read-only search-style agent is fine and cheaper.

## Fan-in / barrier (pattern 6)

A barrier is just: dispatch the fan-out message, then don't start the next
node's prompt until every dispatched node has returned. Only do this when
the next node genuinely needs the whole set (dedup, rank, merge) — if a
node only needs one worker's output, start it as soon as that worker
returns instead of waiting on the others.

## Verifier isolation (pattern 9)

Spawn the verifier as its own subagent call, not a continuation of the
worker's context — it must not have seen the worker's reasoning, only its
output. Use the prompt template in `node-contracts.md`. For a 3-verifier
panel, spawn all three in one message (fan-out), each with the identical
prompt, then require ≥2 agreeing verdicts.

## Failure isolation (pattern 10)

If a spawned node errors, returns unparseable output, or clearly didn't do
its job: treat its result as absent, note it in the round record via
`graph_state.py`, and continue with the rest of the round. Do not abort the
whole round because one node failed — that criterion just stays unmet and
gets picked up by a repair node next round.

If workers must edit overlapping files, isolate with a git worktree per
worker (`git worktree add`) and merge deliberately in the merge node,
rather than letting concurrent writes race on the same files.

## Deterministic edges stay out of the agent layer

Build/test/lint/benchmark commands are not nodes an agent reasons about —
run them directly as shell via `scripts/verify.py`. Only route to an agent
what genuinely needs judgment (does this satisfy an ambiguous criterion?)
or generation (write this code).
