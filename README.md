# knowledge-eng

[Agent Skills](https://agentskills.io/specification) for making agents
more reliable — one for orchestrating a task across a graph of subagents,
one for generating a standalone reliability harness around a single agent
loop. Installable via `npx skills add`, discoverable on
[skills.sh](https://skills.sh).

## Skills

### graph-loop

Turns a task into a small agent graph and runs it to completion on its
own. Most tasks are fine as one agent looping on itself; `graph-loop` is
for the ones that aren't — independent worker nodes running in parallel, a
verifier that isn't the same agent grading its own homework, and rounds
that keep iterating, scoped to only what's still failing, until every
acceptance criterion is actually met (or a stop condition fires and says
so honestly).

Built around the graph-engineering framing: **nodes are jobs, edges are
data that actually moves, shared state is what's passed along.** A single
agent loop is the smallest possible graph — one node, an edge back to
itself.

```
npx skills add arpitmohapatra/knowledge-eng --skill graph-loop
```

```
/graph-loop <describe the task>
```

1. Reads your project (README, manifests, test/build commands) before
   asking anything.
2. Asks only about the gaps it couldn't resolve on its own — usually just
   "what counts as done."
3. Shows you the graph design (nodes, edges, acceptance criteria) once for
   approval.
4. Runs fan-out → verify → repair rounds on its own, gating every
   verifiable criterion through a real shell command, until the task is
   complete or it hits a stop condition — then reports honestly either
   way.

See [`skills/graph-loop/SKILL.md`](skills/graph-loop/SKILL.md) and
`skills/graph-loop/references/` (topology patterns — fan-out, barrier, the
diamond, verifier-on-the-edge, failure isolation — and node/edge contract
templates).

### dynamic-agent-harness

Generates a task-specific reliability harness for an agent — not a generic
starter template, code designed for the task you describe. Based on Tejas
Kumar's (IBM) talk ["Harnesses in AI: A Deep
Dive"](https://www.youtube.com/watch/C_GG5g38vLU): an agent that lies
about success or fails ungracefully is almost never fixed by a better
prompt — it's fixed by wrapping the loop in things a black-box model can't
talk its way around. Six primitives, generated together: a scoped tool
registry, hard guardrails (max iterations, context compaction on a
message-count limit), a bounded agent loop, a **deterministic** verify
step that checks the real tool-call trace instead of trusting the model's
self-report, and deterministic recovery handlers for detected risk points
(auth walls, destructive actions, rate limits) that run outside the
model's control.

```
npx skills add arpitmohapatra/knowledge-eng --skill dynamic-agent-harness
```

```
/dynamic-agent-harness <describe the task>
```

1. Reads the task for risk points (auth, destructive actions, payments,
   rate limits) and detects what's runnable locally.
2. Always asks which language/runtime and LLM SDK to target, plus any
   secret names it can't infer — never for the values.
3. Shows you the harness design (tool registry, guardrails, verify step,
   recovery handlers) once for approval.
4. Generates real working code, then sanity-runs it if the target runtime
   is available, reporting the actual outcome — never a claim the
   generated code works without having executed it.

See [`skills/dynamic-agent-harness/SKILL.md`](skills/dynamic-agent-harness/SKILL.md)
and `skills/dynamic-agent-harness/references/` (the six harness
primitives, risk-point → recovery-handler design, and reference
implementations for Node and Python).

## Validate

```
npx skills-ref validate ./skills/graph-loop
npx skills-ref validate ./skills/dynamic-agent-harness
```

## Security

Both skills execute real commands as part of doing their job — that's not
incidental, it's the thing that makes them trustworthy instead of just
another agent asserting success:

- `graph-loop`'s `scripts/verify.py` runs acceptance-criteria commands via
  shell — the hard gate that checks your build/test/lint commands for
  real. Those commands come from `.graph-loop/state.json`, which the skill
  itself writes from criteria you approve in its design phase, so the
  trust boundary is the same as a `Makefile` or a `package.json` `scripts`
  entry, not untrusted input. `.graph-loop/` is git-ignored by default.
- `dynamic-agent-harness` sanity-runs the code it generates (install +
  execute once, with a hard timeout) before reporting it as working. It
  never writes real secret values into generated files — only variable
  names in `.env.example` — and defaults to a human-approval gate for any
  destructive or paid action a generated harness might take.

Don't point either skill at state/output from someone else's run, and
don't put secrets directly in criteria commands or task descriptions —
both skills capture and store real command output.

## License

MIT — see [LICENSE](LICENSE).
