# Inferring risk points and designing recovery handlers

Phase 1 of `SKILL.md` reads the task description and infers where a bare
agent loop would plausibly lie, stall, or do something dangerous. This is
what makes the generated harness task-specific instead of generic. For
each risk point found, design a **deterministic recovery handler** —
code that runs outside the model's reasoning, checks a concrete condition,
and acts — rather than an instruction hoping the model handles it well.

## Heuristics for spotting risk points in a task description

| Signal in the task | Likely risk | Recovery handler shape |
|---|---|---|
| "log in", "my account", any authenticated site/API | Auth wall mid-task | Deterministic URL/response check → inject credentials from env vars, submit, report back into trace. Credentials never enter the model's context. |
| "delete", "cancel", "pay", "send", "publish", "deploy" | Irreversible/destructive action | Require an explicit confirm step outside the model — either a hard guardrail that blocks the action entirely, or a human-approval gate before the tool call executes. |
| "buy", "purchase", card/payment mentioned | Real-money side effect | Same as destructive — default to blocking with a human gate unless the user explicitly authorized autonomous spend, and cap it. |
| API/service known to rate-limit, or "scrape", "many pages/items" | Rate limiting / lockout | Deterministic backoff-and-retry handler keyed on HTTP 429 / known error signatures, not a model retrying blindly. |
| Any secret, token, password, API key needed | Credential handling | Never put secrets in the system/user prompt or let the model construct requests containing them. Handler reads from env vars and injects at the point of use. |
| Multi-step external side effects (emails sent, records created) | False-success reporting | This is always in scope regardless of other signals — see the verify step below. |

This table is a starting point, not exhaustive — read the actual task and
reason about what a well-intentioned but overconfident model could get
wrong or lie about.

## Verify step design (always required)

Every generated harness gets a verify step, because the demo's central
lesson is that a bare loop lies about success by default. Design it to
check the **tool-call trace**, not the model's final message:
- What tool calls actually happened, in what order, with what results?
- Does the task's definition of done correspond to a specific tool
  call succeeding (e.g. a click that returned a real success signal, a
  file write that's confirmed on disk, an HTTP call that returned 2xx)?
- Explicitly enumerate known failure signatures from the risk table above
  (hit a login page and never recovered, hit a 429 and gave up, a
  destructive action was blocked) and have the verify step return an
  honest failure with a reason for each, rather than falling through to
  "assume success."

Where the task has a criterion a shell command can check directly (tests
pass, a file exists with expected content, a build succeeds), prefer that
over trace inspection — it's strictly more reliable. Trace-based
verification is for criteria that live inside the agent's own tool-use
session (did it actually click the button) where no external command can
observe the result directly.

## Deterministic recovery handler template

```
Trigger: {concrete, checkable condition — e.g. "current URL matches
  '/login'", "last tool result contains HTTP 429", "task requires a
  destructive action and no prior human approval exists in the trace"}

Action (runs as real code, not a model tool call):
  {e.g. read credentials from process.env.SITE_USERNAME / SITE_PASSWORD,
  fill and submit the login form directly via the same session/page
  object the agent's tools use, wait for the redirect away from /login}

Report back into the trace: a synthetic event the agent loop sees on its
  next turn, e.g. {"role": "system", "content": "harness: logged in
  successfully, continue with the original task"} — informs the agent
  without asking it to have handled the sensitive part itself.

Failure of the handler itself: if the deterministic action also fails, or
  its trigger condition can never be satisfied (e.g. no credentials were
  ever provided), return a `recovery_failed` result rather than `null` —
  `null` means "not my problem this turn," `recovery_failed` means "I
  tried and this attempt cannot succeed." The harness loop must terminate
  the attempt immediately on `recovery_failed` rather than looping back
  through the same unmet trigger — see the guardrails note in
  `harness-primitives.md` for why an uncounted retry loop here is a real
  hang, not just a wasted turn.
```

## What NOT to hand to a recovery handler

Anything that's genuinely part of the task's fuzzy reasoning — deciding
*which* item to act on, interpreting ambiguous page content, composing a
message — stays with the model. Recovery handlers are for the narrow,
security- or reliability-critical sub-steps that have one deterministically
correct action once a concrete condition is met. If you find yourself
writing a recovery handler that requires judgment, it's not a recovery
handler — it's just more of the agent's job.
