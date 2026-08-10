# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this repo is

A publishable [Agent Skills](https://agentskills.io/specification) repo,
installable via `npx skills add <owner>/knowledge-eng` and discoverable on
[skills.sh](https://skills.sh) (no separate submit step — listing happens
via install telemetry). It currently contains one skill: `graph-loop`
(`skills/graph-loop/`), which runs a "graph engineering" loop — fan out
worker subagents, verify with an independent node, repair only what's
failing, repeat until acceptance criteria are met.

## Commands

```bash
# Validate SKILL.md frontmatter + naming against the spec
npx skills-ref validate ./skills/graph-loop

# Smoke-test the state store and gate script (stdlib only, no install)
python3 skills/graph-loop/scripts/graph_state.py init --task "test"
python3 skills/graph-loop/scripts/graph_state.py add-criterion --id c1 --text "..." --command "true"
python3 skills/graph-loop/scripts/verify.py --dir .graph-loop   # exit 0 if all verifiable criteria pass
```

There is no build step and no package manager — `scripts/*.py` are stdlib
Python only, by design, so the skill installs and runs with nothing beyond
`python3` on PATH.

## Architecture

The unit of this repo is a **skill directory**, not a package. Per the
Agent Skills spec, `name` in a `SKILL.md`'s frontmatter must equal its
parent directory name — that's why the skill lives at
`skills/graph-loop/` rather than at repo root, even though this repo only
holds one skill today. Adding a second skill means adding a sibling
directory under `skills/`, not restructuring this one.

Within `skills/graph-loop/`, the split follows the spec's **progressive
disclosure** model — an agent loads `name`/`description` at startup for
every installed skill, the full `SKILL.md` body only once the skill
activates, and everything else only on demand:

- `SKILL.md` — the six-phase protocol (recon → gap interview → graph
  design/approval → execute round → gate/iterate → report). Keep it under
  500 lines; anything longer belongs in `references/`.
- `references/` — loaded on demand, not at activation: `patterns.md` (the
  topology patterns — fan-out, barrier, diamond, verifier-on-the-edge,
  failure isolation — and when each applies), `node-contracts.md` (the
  node/edge schema and the verifier/repair/merge prompt templates),
  `engine-agent.md` and `engine-workflow.md` (two interchangeable ways to
  actually run a round — portable subagent fan-out vs. Claude Code's
  Workflow tool; `SKILL.md` picks one at phase 4 based on what's
  available).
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

## Conventions specific to this repo

- Any new skill added under `skills/` needs its own `SKILL.md` with
  frontmatter matching the spec (`name` = directory name, `description`
  stating both what and when, max 1024 chars) — `npx skills-ref validate`
  is the check, not a manual reading of the frontmatter.
- Keep `scripts/` stdlib-only across every skill in this repo; that's what
  lets `npx skills add` install without a dependency step.
