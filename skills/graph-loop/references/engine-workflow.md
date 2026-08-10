# Optional engine: Claude Code Workflow tool

Only relevant in Claude Code, and only when the Workflow tool is available
and the user has opted into multi-agent orchestration (workflows spend a
lot of tokens — see that tool's own gating rules). If the Workflow tool
isn't available or the user hasn't opted in, use `engine-agent.md` instead.
Detect availability by checking whether `Workflow` appears as a callable
tool; never assume it.

When it is available, the six graph-loop phases map onto a single script:
recon and the gap interview stay in the main loop (they need
`AskUserQuestion`, which workflow scripts can't call), then the execution
rounds run as a `Workflow` invocation per round — `pipeline()` for workers
whose downstream stage doesn't need the full set, `parallel()` only where
phase 5's gate genuinely needs everything at once.

```js
export const meta = {
  name: 'graph-loop-round',
  description: 'Run one graph-loop round: fan-out workers, verify, report',
  phases: [{ title: 'Work' }, { title: 'Verify' }],
}

// args = { nodes: [{id, prompt, writes}], criteria: [{id, text}] }
const results = await parallel(
  args.nodes.map(n => () =>
    agent(n.prompt, { label: n.id, phase: 'Work' })
  )
)

// Verifier panel per node output — fan-out again, this is the diamond's
// "work" stage feeding a per-item verify stage. Use pipeline() when each
// node's verifier doesn't need to wait on the others.
const verified = await pipeline(
  results.filter(Boolean).map((r, i) => ({ ...args.nodes[i], output: r })),
  n => parallel([1, 2, 3].map(() => () =>
    agent(
      `Verify: ${n.job}. Output: ${n.output}. Try to refute — default to unsatisfied if unsure. Return JSON {satisfied, evidence}.`,
      { phase: 'Verify', schema: { type: 'object', properties: { satisfied: { type: 'boolean' }, evidence: { type: 'string' } }, required: ['satisfied', 'evidence'] } }
    )
  ))
)

const passed = verified.map(votes =>
  votes.filter(Boolean).filter(v => v.satisfied).length >= 2
)

return { results, verified, passed }
```

Notes:
- `agent()` without `schema` returns raw text; with `schema` it forces a
  structured verdict — use `schema` for every verifier so pass/fail parsing
  is never a string-matching guess.
- Deterministic criteria (build/test/lint) still run via
  `scripts/verify.py` as a plain shell step outside the Workflow script —
  don't reimplement that as an `agent()` call.
- Respect the workflow size guideline in effect for the session; a
  graph-loop round rarely needs more than one worker + one verifier-panel
  per unmet criterion.
- `budget.total`/`budget.remaining()` inside the script line up with this
  skill's own `--budget` flag — thread the user's budget through `args` so
  a `--budget` value stops the round early rather than only being enforced
  by the outer loop.
