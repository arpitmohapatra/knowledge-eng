---
name: dynamic-agent-harness
description: "Generates a task-specific reliability harness for an agent — a bounded agent loop wrapped with a scoped tool registry, guardrails (max iterations, context-compaction on a message-count limit), a deterministic verify step that checks the real tool-call trace instead of trusting the model's self-report, and deterministic recovery handlers for detected risk points (auth walls, destructive actions, rate limits) that run outside the model's control. Always asks which language/runtime and LLM SDK to target, infers guardrails/verify/recovery design from the task, writes real working code, and sanity-runs it when the target runtime is available. Based on Tejas Kumar's IBM talk 'Harnesses in AI: A Deep Dive' — the lesson is harness reliability into the system, don't just prompt harder. Use when the user wants to wrap, harden, or productionize an agent loop, stop an agent from lying about success, add guardrails/verify/deterministic-recovery to an agent, or invokes /dynamic-agent-harness."
license: MIT
compatibility: Code generation has no dependencies beyond python3 (for the recon helper). Sanity-running the generated harness needs the chosen target runtime (Node/npm, Python/pip, etc.) installed locally — degrades to generate-only with a clear reason if that runtime isn't available.
metadata:
  version: "0.1"
---

# /dynamic-agent-harness

Generate a task-specific reliability harness for an agent — not a generic
starter template, a harness *designed for this task*, following the
reference architecture in `references/`. Built on one lesson from the
source talk: an agent that lies about success, or fails ungracefully, is
almost never fixed by a better prompt. It's fixed by wrapping the loop in
things a black-box model can't talk its way around — a scoped tool
registry, hard guardrails, a verify step that reads the real trace instead
of the model's summary, and deterministic recovery handlers for the
specific ways this task can go sideways.

Six primitives, always present in some form: **tool registry, model,
context management, guardrails, agent loop, verify step.** See
`references/harness-primitives.md` for the full breakdown and the talk's
demo (bare loop → guardrails → verify → deterministic recovery handler,
same prompt throughout, radically different outcome each step).

## Usage

```
/dynamic-agent-harness <task description>       # full pipeline, asks stack + gaps, generates + sanity-runs
/dynamic-agent-harness <task> --lang node        # skip the language question
/dynamic-agent-harness <task> --dir <path>       # output directory (default: ./harness-out)
/dynamic-agent-harness <task> --no-run           # generate only, skip the sanity-run step
```

## What You Must Do When Invoked

### Phase 0 — Check the interpreter

```bash
if ! command -v python3 >/dev/null 2>&1; then
    echo "dynamic-agent-harness needs python3 on PATH for its recon helper."
    exit 1
fi
```

`scripts/detect_runtime.py` is stdlib only. Reference it by path from the
skill directory; substitute the installed path for `SKILL_DIR` below.

### Phase 1 — Recon (silent, read-only)

Before asking anything:
- Read the task description closely. Note anything it implies about
  auth, destructive/irreversible actions, payments, rate-limited APIs, or
  other side effects — this seeds the risk table in phase 2/3.
- Run the runtime detector to see what's actually available locally and
  whether the project already has a manifest suggesting a stack:
  ```bash
  python3 SKILL_DIR/scripts/detect_runtime.py .
  ```
  Use its `suggested_stack` only as a *default suggestion* in the phase 2
  question — never as a substitute for asking, since language/runtime is
  always asked explicitly for this skill.
- Note whether an output directory is implied by the task or the project
  layout (e.g. an existing `agents/` or `bots/` folder).

### Phase 2 — Gap interview

Ask via `AskUserQuestion`, capped at 4 questions per round, up to 2
rounds. Two of these are effectively always asked; the rest only if
recon/task text didn't resolve them:

- **Language/runtime + LLM SDK/provider** — always ask, regardless of
  what `detect_runtime.py` suggests. Offer the detected suggestion as the
  recommended option, but let the user choose freely (any language is
  valid — for anything other than Node or Python, adapt the pattern from
  `references/harness-primitives.md` and whichever of
  `template-node.md` / `template-python.md` is structurally closer).
- **Output directory** — ask if not inferable, default `./harness-out`.
- **Secrets the task implies** (from the phase 1 risk scan) — ask for the
  *names* of any credentials/tokens a recovery handler will need (e.g.
  "what env var should hold the login password?"), never for actual
  secret values in chat. Real values go in a local `.env` the user fills
  in after generation.
- **Destructive/payment autonomy** — if the task implies an irreversible
  or paid action, ask whether the harness may execute it autonomously or
  must gate it behind human approval. Default when unstated: gate it.
- **Definition of done**, if the task doesn't make it obvious — this
  drives the verify step design in phase 3.

If recon + task text resolve everything except the mandatory
language/runtime question, say so in one line and ask only that.

### Phase 3 — Design the harness (one approval, then generate)

Using `references/harness-primitives.md` (the six primitives) and
`references/risk-detection.md` (risk table → recovery handler design),
write `HARNESS_SPEC.md` from `assets/HARNESS_SPEC.template.md`: tool
registry scoped to exactly what this task needs, guardrail numbers sized
to the task (a five-click task doesn't need max_iterations=50), the
verify step's concrete success/failure conditions, and one recovery
handler per detected risk point with its deterministic trigger and
required secret names.

Print the spec's tool registry, guardrails, verify step, and risk/recovery
table. Ask for one approval. If the user requests changes, revise and ask
again. Once approved, proceed to phase 4.

### Phase 4 — Generate the harness code

Write the file layout from `references/template-node.md` or
`references/template-python.md` (or the adapted pattern for another
chosen stack) into the approved output directory: entrypoint, harness
module (nested attempt loop, guardrails, context compaction), verify
module, one file per recovery handler, scoped tool registry, `.env.example`
listing required secret names only, and a short generated `README.md`
telling the user how to install deps, set secrets, and run it.

Keep every module doing one job — this mirrors the harness's own design
principle: the entrypoint stays thin, guardrails/context/verify/recovery
each live in their own file, nothing is a monolith.

**The loop's iteration counter must increment on every pass — model turns
and recovery-handler passes alike — and a recovery handler that reports
`recovery_failed` must terminate the attempt immediately.** This was
caught by actually running the reference pattern against an unrecoverable
trigger (permanently missing credentials): an earlier draft only counted
model turns, so the handler spun on the same unmet trigger forever and
OOM'd in under a second, completely bypassing `max_iterations`. The
templates now bake in the fix — don't regenerate the older, unsafe shape
described anywhere else you might have seen this pattern.

### Phase 5 — Sanity-run

Skip entirely, and say so, if `--no-run` was passed or if
`detect_runtime.py`'s output shows the chosen runtime isn't available
locally.

Otherwise, actually install dependencies and run the generated harness
once (e.g. `npm install && npm run start`, or `pip install -r
requirements.txt && python3 -m src.main`), **with a hard wall-clock
timeout** — a runaway loop in generated code is a real failure mode (see
above), not a hypothetical one, and the sanity-run must not be able to
hang the whole skill. Capture real stdout/stderr and the exit status. This
is the same honesty rule as everywhere else in this skill family: never
claim the generated code works without having actually executed it. If it
fails because a secret is missing (expected — real values aren't provided
during generation), report that plainly as "ran, hit expected
missing-secret error" rather than as an unexplained failure. If it hits
the timeout, report that plainly too — it means the generated guardrails
didn't bound the loop and the code needs a fix, not a longer timeout.

### Phase 6 — Report

Write `RUN_REPORT.md` from `assets/RUN_REPORT.template.md`: what was
generated and where, the guardrail/verify/recovery design, the real
sanity-run outcome (or the specific reason it was skipped), and the
concrete next steps (fill in `.env`, install command if skipped, run
command). Print this summary directly to the user — don't make them open
the file to learn whether the sanity run passed.

## Trust model

Phase 3's approval covers the **spec** (tool registry, guardrails, verify
step, risk/recovery table) — not a line-by-line review of the generated
code. The task description is free text that flows directly into phase 4's
codegen; nothing between approval and phase 5's sanity-run inspects the
generated files for drift from the approved spec before executing them.
Same trust boundary as running `npm create` or a scaffolding CLI on a task
description you didn't fully vet: treat the task description as trusted
input, same as you would code you're about to run locally. For a task
description from an untrusted source (e.g. pasted from an external ticket
or issue), read the generated code in the output directory before running
it, or pass `--no-run` and review first.

## Honesty rules

- Never report a sanity-run as passing without a real captured exit code
  from an actual command.
- Never write a real secret value into generated files — names only, in
  `.env.example`; real values are the user's to fill in locally.
- Never let a recovery handler perform a destructive or paid action the
  user didn't explicitly authorize in phase 2 — default to a human gate.
- Never generate a verify step that trusts the model's own claim of
  success — it must check the trace or an external, checkable condition.
- If the requested language/runtime isn't available locally to sanity-run,
  say so plainly rather than skipping silently.
