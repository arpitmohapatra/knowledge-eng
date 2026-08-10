# dynamic-agent-harness report — {TASK_ONE_LINE}

## Generated

- Output directory: {path}
- Stack: {language/runtime + SDK}
- Files written: {count} ({list of top-level files})

## Harness design

- Guardrails: max_iterations={N}, max_messages={N}, max_attempts={N}
- Verify step: {one-line summary of what it checks}
- Recovery handlers: {list, or "none — no risk points detected in the task"}

## Sanity run

Status: **{RAN — PASSED | RAN — FAILED | SKIPPED}**

{if ran: the actual command(s) used to install + run, and real captured
output/exit code — never a claim of success without this evidence}

{if skipped: the specific reason — e.g. "{runtime} not found on PATH" or
"--no-run was passed"}

## Next steps for the user

- Copy `.env.example` to `.env` and fill in: {secret names}
- {any other setup step, e.g. "run `npm install`" if sanity-run was skipped}
- {how to run it: exact command}

---
Honesty rule: the sanity-run status above reflects a real command
execution or an explicit reason it was skipped — never an assumption that
generated code works.
