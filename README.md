# graph-loop

An [agent skill](https://agentskills.io/specification) that turns a task
into a small agent graph and runs it to completion on its own.

Most tasks are fine as one agent looping on itself. `graph-loop` is for
the ones that aren't — where you want independent worker nodes running in
parallel, a verifier that isn't the same agent grading its own homework,
and rounds that keep iterating, scoped to only what's still failing, until
every acceptance criterion is actually met (or a stop condition fires and
says so honestly).

Built around the graph-engineering framing: **nodes are jobs, edges are
data that actually moves, shared state is what's passed along.** A single
agent loop is the smallest possible graph — one node, an edge back to
itself. This skill helps you decide when a task has outgrown that, design
the graph, and run it.

## Install

```
npx skills add arpitmohapatra/knowledge-eng
```

This installs the `graph-loop` skill (from `skills/graph-loop/`) into your
agent's skills directory. Works with any agent that supports the
[Agent Skills](https://agentskills.io/specification) format — Claude
Code, Cursor, Windsurf, GitHub Copilot, and others listed on
[skills.sh](https://skills.sh).

## Use

```
/graph-loop <describe the task>
```

The skill will:
1. Read your project (README, manifests, test/build commands) before
   asking anything.
2. Ask only about the gaps it couldn't resolve on its own — usually just
   "what counts as done."
3. Show you the graph design (nodes, edges, acceptance criteria) once for
   approval.
4. Run fan-out → verify → repair rounds on its own, gating every
   verifiable criterion through a real shell command, until the task is
   complete or it hits a stop condition — then reports honestly either
   way.

See [`skills/graph-loop/SKILL.md`](skills/graph-loop/SKILL.md) for the
full protocol, and `skills/graph-loop/references/` for the underlying
topology patterns (fan-out, barrier, the diamond, verifier-on-the-edge,
failure isolation) and node/edge contract templates.

## Repo layout

```
skills/graph-loop/
├── SKILL.md              # the protocol an agent follows
├── references/           # patterns, node contracts, engine recipes
├── assets/                # GRAPH_SPEC.md / RUN_REPORT.md templates
└── scripts/               # graph_state.py, verify.py — stdlib-only, no install step
```

## Validate

```
npx skills-ref validate ./skills/graph-loop
```

## Security

`scripts/verify.py` runs acceptance-criteria commands via shell — that's
the point, it's the hard gate that checks your build/test/lint commands
for real. Those commands come from `.graph-loop/state.json`, which the
skill itself writes from criteria you approve in phase 3, so the trust
boundary is the same as a `Makefile` or a `package.json` `scripts` entry,
not untrusted input. Don't point it at a state file from someone else's
run, and don't put secrets in your criteria commands — `verdict.json`
stores their output verbatim. `.graph-loop/` is git-ignored by default.

## License

MIT — see [LICENSE](LICENSE).
