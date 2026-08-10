# The six harness primitives

Source: Tejas Kumar (IBM), ["Harnesses in AI: A Deep Dive"](https://www.youtube.com/watch/C_GG5g38vLU),
[slides/demo repo](https://github.com/TejasQ/basically-ai-harness).

## Why a harness at all

You rent a model. It's a black box, non-deterministic, and can change
underneath you. A harness is what a mountain climber clips into a stable
anchor, or what a dog owner puts on a dog — it's *everything around the
model that gives it grounding in reality*, so the black box can't drift
off the rails. The name of the game is reliability, not a better prompt.

**Core lesson from the talk's live demo:** the agent went from lying about
success ("clicked upvote" when it hadn't), to honestly failing (correctly
reporting the login wall it hit), to actually succeeding — and the system
prompt was never touched once across all three versions. Every change was
structural scaffolding around the loop, not different words to the model.
Default instinct when an agent misbehaves is "prompt it harder." That is
usually the wrong lever. The right lever is the harness.

## The six primitives

Every agent harness has the same moving parts. Not every task needs all
six elaborately built out, but check each one deliberately rather than
skipping it by default.

### 1. Tool registry

The scoped set of actions the agent may take — read file, write file, run
bash, click a button, call an API. Least privilege: give the agent only
the tools its task needs, not a general-purpose toolbox. In the demo this
was literally a list of `{name, description, parameters, execute}` tool
definitions handed to the model.

### 2. Model

Which model, which provider, and — importantly — the harness should work
even with a *weak* model. The demo deliberately used GPT-3.5 Turbo (a 2023
model) to prove the point: a great harness lets you do more with a cheap
model, because the harness — not the model's judgment — carries the
reliability burden. Design for the cheapest model that can still reason
about the task; the harness makes up the difference.

### 3. Context management

Primitives for keeping the running conversation/trace bounded: compaction,
summarization, trimming. The demo's compactor was intentionally naive —
always keep the system prompt, the user prompt, and the last N messages;
drop everything else in the middle once a message-count guardrail fires.
Naive is an acceptable starting point; the point is that *something*
bounds context growth deterministically, not that the model manages its
own memory.

### 4. Guardrails

Hard limits enforced by code, not by asking the model nicely:
- **Max iterations / max steps** — kill the run past N tool calls. Prevents
  runaway loops and runaway spend.
- **Max messages → trigger context compaction** — see above.
- **Max attempts** — see agent loop below; bound retries, don't let a
  failing task retry forever.

A guardrail is defined by "if this numeric/structural condition is hit,
take this deterministic action" — never by an instruction to the model.

**Count every loop pass, not just model turns.** If a recovery handler can
short-circuit the model for a turn (primitive 6 below), the iteration
counter must still increment on that pass. A handler whose trigger never
clears — permanently missing credentials, a permission that will never be
granted — otherwise loops forever, uncounted, and `max_iterations` never
fires. This isn't theoretical: the reference templates in
`template-node.md`/`template-python.md` had exactly this bug in an earlier
draft, caught only by actually running the pattern against an unrecoverable
trigger — it OOM'd in under a second. Generate the loop so the counter is
incremented unconditionally at the top of every pass, and have a failed
recovery handler terminate the attempt immediately rather than retry
against an unchanged condition.

### 5. Agent loop (possibly nested)

The `while(true) { call model; check for stop; else push history }` loop
is the baseline. A harness often wraps *that* loop in an outer loop: the
demo's `runHarness` retried `runHarnessAttempt` up to `maxAttempts` times,
where each attempt was itself a full bounded agent loop. This is what lets
a harness recover from a failed attempt without restarting the whole task
from scratch conceptually — attempt 2 starts informed by why attempt 1
failed (see verify step).

### 6. Verify step

The most important primitive and the one most often missing. After the
agent claims success, check independently — from the **tool-call trace**,
not from the model's own summary — whether it's actually true. The demo's
`verifySuccessfulUpvote()` walked the pushed history events looking for a
real upvote-click event, and explicitly special-cased known failure modes
(hit a login wall, ended up on a redirect URL never recovered from) to
return an honest failure rather than let the model's optimistic self-report
stand. **Never trust the model's claim of success — trust the trace.**

## Deterministic recovery handlers

A step beyond verification: when the harness *detects* a known risk point
deterministically (e.g. current URL matches a login page), it can act
*instead of* the agent — inject credentials, submit a form, retry a rate
limit — using code that has access to secrets the agent itself never sees,
then report back into the trace ("harness logged you in, continue") so the
agent proceeds informed. This is the pattern in `risk-detection.md`: pull
anything security- or side-effect-sensitive out of the model's hands
entirely and handle it deterministically in the harness layer.

## What dynamic-agent-harness generates

Given a task, this skill designs and writes code implementing all six
primitives, scoped to that task specifically — not a generic template.
"Dynamic" per the talk's own closing idea: the harness is synthesized
*for this task*, informed by what could plausibly go wrong with it,
rather than being a one-size-fits-all boilerplate the user adapts by hand.
