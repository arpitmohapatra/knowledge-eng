# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this repo is

A publishable [Agent Skills](https://agentskills.io/specification) repo,
installable via `npx skills add <owner>/knowledge-eng` and discoverable on
[skills.sh](https://skills.sh) (no separate submit step — listing happens
via install telemetry). Two skills today:

- `graph-loop` (`skills/graph-loop/`) — runs a "graph engineering" loop:
  fan out worker subagents, verify with an independent node, repair only
  what's failing, repeat until acceptance criteria are met.
- `dynamic-agent-harness` (`skills/dynamic-agent-harness/`) — generates a
  task-specific reliability harness (tool registry, guardrails, bounded
  loop, trace-based verify step, deterministic recovery handlers) as real
  working code around a single agent loop, then sanity-runs it.

They solve different problems: `graph-loop` orchestrates *this* agent
session's own subagents to complete a task; `dynamic-agent-harness`
generates a standalone code artifact that hardens *someone else's* agent
loop (any language/runtime, chosen per run).

## Commands

```bash
# Validate SKILL.md frontmatter + naming against the spec
npx skills-ref validate ./skills/graph-loop
npx skills-ref validate ./skills/dynamic-agent-harness

# graph-loop: smoke-test the state store and gate script (stdlib only)
python3 skills/graph-loop/scripts/graph_state.py init --task "test"
python3 skills/graph-loop/scripts/graph_state.py add-criterion --id c1 --text "..." --command "true"
python3 skills/graph-loop/scripts/verify.py --dir .graph-loop   # exit 0 if all verifiable criteria pass

# dynamic-agent-harness: smoke-test the runtime detector (stdlib only)
python3 skills/dynamic-agent-harness/scripts/detect_runtime.py .
```

There is no build step and no package manager — `scripts/*.py` are stdlib
Python only, by design, so the skill installs and runs with nothing beyond
`python3` on PATH.

## Architecture

The unit of this repo is a **skill directory**, not a package. Per the
Agent Skills spec, `name` in a `SKILL.md`'s frontmatter must equal its
parent directory name — that's why each skill lives under `skills/<name>/`
rather than at repo root. A third skill means adding another sibling
directory under `skills/`, not restructuring the existing ones.

Both skills follow the same internal split, driven by the spec's
**progressive disclosure** model — an agent loads `name`/`description` at
startup for every installed skill, the full `SKILL.md` body only once the
skill activates, and everything else only on demand. `SKILL.md` itself
stays under 500 lines; anything longer belongs in `references/`.

### `graph-loop`

- `SKILL.md` — the six-phase protocol (recon → gap interview → graph
  design/approval → execute round → gate/iterate → report).
- `references/` — loaded on demand: `patterns.md` (the topology patterns —
  fan-out, barrier, diamond, verifier-on-the-edge, failure isolation — and
  when each applies), `node-contracts.md` (the node/edge schema and the
  verifier/repair/merge prompt templates), `engine-agent.md` and
  `engine-workflow.md` (two interchangeable ways to actually run a round —
  portable subagent fan-out vs. Claude Code's Workflow tool; `SKILL.md`
  picks one at phase 4 based on what's available).
- `assets/` — the two Markdown templates (`GRAPH_SPEC.template.md`,
  `RUN_REPORT.template.md`) that phases 3 and 6 fill in and write to
  `.graph-loop/` in whatever project the skill is invoked on.
- `scripts/` — the only two places state is deterministic instead of
  agent-judged. `graph_state.py` owns `.graph-loop/state.json` (task,
  criteria, scope, rounds) through an `init/get/set/add-criterion/
  set-criterion-status/append-round/dump/status` CLI, so round-tracking
  never costs a model call. `verify.py` is the hard gate: it runs every
  criterion that has a `--command` as a real subprocess and will not mark
  something passed without a captured `exit_code == 0` — soft criteria
  with no command are reported as `manual` and left to the verifier panel
  described in `node-contracts.md`, not to this script.

`.graph-loop/` (state, verdict, generated spec/report) is per-invocation
output written into whatever project the skill runs against — it is not
part of this repo's own tree; a stray one here would only be from local
testing.

### `dynamic-agent-harness`

- `SKILL.md` — the six-phase protocol (recon → gap interview, always
  including language/runtime → harness design/approval → generate code →
  sanity-run → report).
- `references/` — `harness-primitives.md` (the six primitives: tool
  registry, model, context management, guardrails, agent loop, verify
  step — distilled from the source talk), `risk-detection.md` (heuristics
  for inferring auth/destructive/rate-limit risk points from a task
  description and designing a deterministic recovery handler for each),
  `template-node.md` and `template-python.md` (concrete, runnable
  reference implementations of the harness pattern — phase 4 adapts
  whichever is structurally closer for any other chosen stack).
- `assets/` — `HARNESS_SPEC.template.md` and `RUN_REPORT.template.md`,
  filled in by phases 3 and 6 and written into the generated output
  directory (default `./harness-out/`) alongside the generated code.
- `scripts/detect_runtime.py` — stdlib-only recon helper that reports
  which language runtimes/package managers are on PATH and what manifest
  files the target project already has, used to suggest (never assume) a
  default in phase 2's language question and to decide whether phase 5
  can actually sanity-run the generated code.

**A correctness pitfall specific to this skill, already fixed in the
templates but worth knowing if you touch them:** the generated harness's
loop must increment its iteration counter on *every* pass — model turns
and recovery-handler passes alike — and a recovery handler reporting
`recovery_failed` must terminate the attempt immediately. An earlier draft
only counted model turns; a handler with a permanently-unmet trigger (e.g.
missing credentials) spun forever, uncounted, and OOM'd in under a second
in testing. See the guardrails section of `harness-primitives.md`.

## Conventions specific to this repo

- Any new skill added under `skills/` needs its own `SKILL.md` with
  frontmatter matching the spec (`name` = directory name, `description`
  stating both what and when, max 1024 chars) — `npx skills-ref validate`
  is the check, not a manual reading of the frontmatter. Multi-line or
  punctuation-heavy `description` values need YAML quoting (a bare colon
  followed by a space anywhere in the value breaks the plain-scalar
  parse) — quote the whole field when in doubt.
- Keep `scripts/` stdlib-only across every skill in this repo; that's what
  lets `npx skills add` install without a dependency step.
- Both skills' honesty rule is the same: never report a check, run, or
  verification as passing without a real captured result behind it. Don't
  weaken that when extending either skill.
