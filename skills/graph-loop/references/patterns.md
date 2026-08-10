# Graph topology patterns

Source: the graph-engineering framing (nodes = jobs, edges = data that moves,
shared state = what flows). A single agent loop is the degenerate graph: one
node with an edge back to itself. Reach for the patterns below only when a
task genuinely needs more than that — separate concerns, separate models,
or real concurrency.

## 1. Nodes are jobs, edges are what flows

A node is one job: one subagent call, or one deterministic script. Give it a
narrow prompt, scoped tools, and a bounded output. An edge exists only when
data actually moves across it — if node B doesn't read anything node A
produced, there is no edge, just an ordering assumption. Delete those.

## 2. Your first draft is a degenerate graph

Most first attempts at a task are a straight line: step 1, step 2, step 3,
each waiting on the last. Before executing, look for steps that don't
actually depend on each other's *output* (only on convention/habit) — those
become parallel nodes.

## 3. Give every node a contract

Each node's prompt should state: what it reads (inputs), what it must
produce (output shape — prefer a JSON schema for anything downstream will
parse), and what it must NOT touch (files/scope out of bounds). A node
without a contract can't be verified or safely re-run.

## 4. Name edges by the data, not the order

"Then run the reviewer" is an ordering. "Reviewer reads `draft.patches` and
writes `review.verdict`" is a contract. Named-by-data edges make it obvious
when a node can be swapped for deterministic code (e.g. a linter instead of
an agent) or dropped because nothing downstream reads its output.

## 5. Fan out with parallel work

Independent nodes — same input, disjoint scope, no shared file writes — run
concurrently. In portable form: spawn each as a separate subagent call in
one message so they run in parallel (see `engine-agent.md`). In Claude Code
with the Workflow tool: `parallel(items.map(i => () => agent(...)))`.

Isolate scope so workers can't collide: assign each worker a disjoint file
set, or use a worktree per worker if they must touch overlapping files (see
pattern 10).

## 6. Fan in only at a real barrier

A barrier — waiting for every parallel node before continuing — is
justified only when the next step genuinely needs the *whole* set: dedup
across all findings, rank/select the best of several attempts, or merge
outputs that must not collide. If the next node only needs one worker's
output, don't make it wait for the others.

## 7. The diamond: split → work → merge

The canonical topology for "do N things, then combine them":
```
        ┌─→ worker A ─┐
task ───┼─→ worker B ─┼─→ merge/synthesize
        └─→ worker C ─┘
```
Split dispatches disjoint or independently-verifiable sub-tasks. Merge is
usually deterministic code (concatenate, dedupe) or one synthesis agent that
reads all worker outputs and produces the combined result — never re-does
the workers' jobs.

## 8. Route edges at runtime with a conditional

After a node returns, branch on its output rather than hardcoding the next
step: if `review.passed`, proceed to merge; if not, route back to a repair
node scoped to what failed. This is what makes round N+1 different from
round N — it targets only the failing criteria (see `node-contracts.md` and
phase 5 of `SKILL.md`).

## 9. Put a verifier on the edge

Before a node's output is trusted downstream, a *separate* node checks it —
different context, ideally adversarial framing ("try to find a reason this
is wrong / incomplete"), required to cite evidence rather than assert. Never
let a node grade its own work. Use a panel of 3 independent verifiers for
soft/subjective criteria; require ≥2 agreement before marking something
passed. Verifiers are read-only — they report a verdict, they don't fix.

## 10. Isolate nodes so one failure can't poison the graph

In a straight line, node C failing kills D and everything after. In a
graph, a failed node should degrade to "this criterion still unmet" —
everything else continues. Practically:
- A subagent that errors or returns garbage → treat its output as `null`,
  log it, don't let it corrupt shared state.
- Parallel workers editing files should not share file scope; if they must,
  isolate with a git worktree per worker and merge deliberately.
- Deterministic edges (build/test/lint) should run as real shell commands,
  not be delegated to an agent that might hallucinate a pass.

## When NOT to build a graph

If one well-scoped agent with a single verifier step solves the task,
that's correct — stop there. A graph earns its complexity only when nodes
are genuine specialties (different model, different tool scope, a
dedicated read-only checker) or when independent work can run concurrently
for real wall-clock savings. "Summarize this file" does not need five
nodes.
