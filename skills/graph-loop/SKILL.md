---
name: graph-loop
description: Turns a task into an agent graph (nodes = subagent jobs, edges = data contracts, shared state = what flows between them), asks the user only for gaps its own recon can't resolve, gets one approval on the graph design, then runs fan-out/verify/repair rounds autonomously until every acceptance criterion is met or a stop condition is hit. Use when a task needs more than one agent working from a straight-line script — parallel workers, an independent verifier, or several iterate-until-done rounds — and should finish unattended once scoped. Triggers on "graph engineering", "agent graph", "run this end to end", "build a loop that verifies itself", or "/graph-loop".
license: MIT
compatibility: Works in any agent host that can spawn subagents and run shell commands; falls back to strict sequential execution if the host can't spawn subagents in parallel. Optional Workflow-tool engine in Claude Code (see references/engine-workflow.md).
metadata:
  version: "0.1"
---

# /graph-loop

Turn a task into a small agent graph — parallel worker nodes, an
independent verifier on every edge, deterministic gates for anything a
shell command can decide — and run it to completion without babysitting.
Built around the graph-engineering framing: **nodes are jobs, edges are
data that actually moves, shared state is what's passed along, and a
single agent loop is just the smallest possible graph (one node, an edge
back to itself).** Reach for more nodes only when the task genuinely needs
them — see `references/patterns.md` for when that is and isn't true.

## Usage

```
/graph-loop <task description>                 # full pipeline, asks for gaps, then runs
/graph-loop <task> --rounds N                   # cap iteration rounds (default 5)
/graph-loop <task> --budget N                   # cap token budget across all rounds
/graph-loop <task> --dry-run                    # recon + interview + graph design only, no execution
/graph-loop <task> --engine agent|workflow|auto  # default auto: use Workflow tool if available, else agent fan-out
/graph-loop --resume                            # reload .graph-loop/state.json and continue where it left off
```

## What graph-loop is for

Most tasks are fine as a single agent loop — do the thing, check it, fix
it, done. Reach for graph-loop when a task actually needs more than that:
independent pieces of work that can run in parallel, a check that must be
done by someone other than the implementer, or a job you want to hand off
and have iterate on its own until it's genuinely finished — not just until
one pass looks plausible.

Three things this gives you that a single loop doesn't:
1. **An honest gate.** Every criterion that can be checked by a shell
   command is checked by a shell command (`scripts/verify.py`), not judged
   by an agent's say-so. Soft criteria go to an adversarial verifier panel
   that has to cite evidence, not just assert.
2. **Scoped repair, not blanket redo.** Round N+1 only touches what's
   still failing. Passing work doesn't get re-litigated.
3. **A run report that doesn't lie.** If it stops before everything
   passes, the report says so and names the blocker — it does not claim
   success.

## What You Must Do When Invoked

Follow these phases in order. Do not skip the gap interview even for
tasks that look simple — recon usually resolves most of it, so the actual
interview is often short or empty, but check first.

### Phase 0 — Check the interpreter

```bash
if ! command -v python3 >/dev/null 2>&1; then
    echo "graph-loop needs python3 on PATH for its state store and gate script."
    exit 1
fi
mkdir -p .graph-loop
```

The two scripts (`scripts/graph_state.py`, `scripts/verify.py`) are stdlib
only — no install step, no dependency check needed beyond `python3`
existing. Reference them by path from the skill directory throughout;
substitute the actual installed path for `SKILL_DIR` below.

If `.graph-loop/state.json` already exists and `--resume` was not passed,
ask the user whether to resume the existing run or start over
(`--force` on init overwrites).

### Phase 1 — Recon (silent, read-only, no subagents)

Before asking the user anything, gather what you can cheaply:
- Read the task string closely — what's explicit, what's implied.
- Glob the project root: README, CLAUDE.md/AGENTS.md, package manifests
  (`package.json`, `pyproject.toml`, `Cargo.toml`, `go.mod`, ...).
- Detect test/build/lint commands from those manifests (`npm test`,
  `pytest`, `cargo test`, `make test`, existing CI config) — these become
  candidate criterion commands.
- Detect language(s), VCS state (`git status` — is the tree clean?), and
  whether this looks like a new task or continuation of existing work.

Hold the result as your internal understanding draft. Do not print a
summary yet — fold it straight into phase 2.

### Phase 2 — Gap interview

Ask **only** what phase 1 could not resolve, via `AskUserQuestion`. Cap at
4 questions per round, at most 2 rounds. Check each slot below against
your recon draft before including it — most tasks skip most of these:

- **Definition of done** — the acceptance criteria list. (Almost always
  needs asking — recon can't invent scope.)
- **Verification commands** — for criteria that sound testable, confirm
  the exact command if recon's guess is ambiguous (e.g. multiple test
  suites, no manifest found).
- **Scope** — files/dirs in bounds, anything explicitly out of bounds.
  Skip if the task already names a clear path.
- **Constraints** — no new dependencies, no network access, style/runtime
  target. Skip if nothing project-specific applies.
- **Autonomy** — may it edit files / run destructive commands / commit?
  Default when unstated: edit yes, commit no, destructive no. Only ask if
  the task implies something riskier than that default.
- **Bounds** — max rounds and budget, if not passed as flags. Defaults:
  5 rounds, no token budget.

If everything above is either inferable or already covered by flags, skip
the interview entirely and say so in one line before moving to phase 3.

### Phase 3 — Design the graph (one approval, then stop asking)

Write `.graph-loop/GRAPH_SPEC.md` from `assets/GRAPH_SPEC.template.md`,
filled in with the criteria and scope from phases 1–2 and a node/edge
design per `references/patterns.md` and `references/node-contracts.md`.
Keep the node count minimal — see "When NOT to build a graph" in
`patterns.md`. Most tasks need 1-3 worker nodes, one verifier (or panel),
and a merge step only if there's more than one worker.

Initialize state and register criteria:
```bash
python3 SKILL_DIR/scripts/graph_state.py init --task "TASK_TEXT"
python3 SKILL_DIR/scripts/graph_state.py add-criterion --id c1 --text "TEXT" --command "CMD"
python3 SKILL_DIR/scripts/graph_state.py add-criterion --id c2 --text "TEXT"   # no --command = manual/verifier-judged
python3 SKILL_DIR/scripts/graph_state.py set max_rounds N
python3 SKILL_DIR/scripts/graph_state.py set budget_tokens N   # or leave unset
```

Print the topology (the mermaid block) and the criteria table from the
spec. Ask for one approval. If the user asks for changes, revise the spec
and criteria, then ask again. Once approved:

- If `--dry-run` was passed: stop here. Tell the user the spec is ready at
  `.graph-loop/GRAPH_SPEC.md` and how to resume execution.
- Otherwise: proceed to phase 4.

### Phase 4 — Execute a round

Pick the engine: `--engine workflow` (or `auto` when the Workflow tool is
available and this session has opted into multi-agent orchestration) uses
`references/engine-workflow.md`; otherwise use `references/engine-agent.md`.
Both implement the same patterns from `references/patterns.md`:

1. Fan out independent worker nodes — all spawn calls in one batch, never
   one-at-a-time. Each worker gets its contract from
   `references/node-contracts.md` (narrow job, explicit reads/writes,
   explicit must-not-touch).
2. Fan in at a barrier only where the next step genuinely needs the full
   set (merge/dedupe/rank). Otherwise let downstream nodes start as soon
   as their specific input is ready.
3. Deterministic edges (build, test, lint, format) never go through an
   agent — they run as shell, folded into phase 5's gate.
4. If a node fails or returns garbage, record it and continue the round —
   one dead node must not block the rest. Don't let a failed node's
   output flow downstream as if it succeeded.

Record what ran (you'll append it to state in phase 5):
node ids dispatched, which returned usable output, which didn't.

### Phase 5 — Gate and decide whether to iterate

Run the hard gate:
```bash
python3 SKILL_DIR/scripts/verify.py --dir .graph-loop
```
This runs every criterion that has a `--command`, for real, and writes
`.graph-loop/verdict.json`. Read it — do not take a node's self-report as
a substitute for this.

For criteria with no command (manual/subjective), run the verifier-panel
pattern from `references/node-contracts.md`: 3 independent verifier
nodes, ≥2 must agree `satisfied: true` with quoted evidence.

Update state with what happened this round:
```bash
python3 SKILL_DIR/scripts/graph_state.py set-criterion-status c1 passed --evidence "pytest: 12 passed in 1.2s"
python3 SKILL_DIR/scripts/graph_state.py set-criterion-status c2 failed --evidence "verifier: 1/3 satisfied — missing edge case for empty input"
echo '{"nodes_run": [...], "newly_passed": [...], "notes": "..."}' > /tmp/round.json
python3 SKILL_DIR/scripts/graph_state.py append-round --file /tmp/round.json
```

Then decide:
- **All criteria passed** → go to phase 6.
- **Some still failing, and none of the stop conditions below are met** →
  go back to phase 4 for round N+1, but scope the new round's nodes to
  *only* the still-failing criteria (repair node template in
  `node-contracts.md`). Never re-run a blanket redo of passing work.
- **Stop conditions** (check every round): max rounds reached; budget
  exhausted; two consecutive rounds with zero newly-passing criteria
  (this means iterating isn't working — stop and report, don't loop
  forever); or a failing criterion clearly needs a human decision (e.g.
  ambiguous requirement, credentials needed, destructive action needed
  that autonomy settings forbid). On any stop condition, set
  `python3 SKILL_DIR/scripts/graph_state.py set status incomplete` and
  `set stop_reason "..."`, then go to phase 6 anyway — always report,
  never just silently stop.

### Phase 6 — Report

Write `.graph-loop/RUN_REPORT.md` from `assets/RUN_REPORT.template.md`:
the criteria table with real evidence per row, the round-by-round node
trace from state, anything explicitly out of scope, and cost if a budget
was set. Then print the criteria table and the status line to the user
directly — don't make them open the file to learn whether it finished.

## Honesty rules

- Never mark a criterion passed without evidence a shell command or a
  majority verifier verdict actually produced — no exceptions for "it
  looks right."
- Never let a node grade its own output. Verification is always a
  separate node/context from the one that did the work.
- Never silently drop a failing criterion at the max-round stop — report
  it as unmet, with the last evidence you have for why.
- Never re-run a node whose criterion already passed just because other
  criteria are still open.
- If the host can't spawn subagents in parallel, say so and run
  sequentially rather than pretending to fan out.
