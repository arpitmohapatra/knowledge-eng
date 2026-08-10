# Reference template — Python

Adapt this structure when the chosen stack is Python, against any
chat-completions-style SDK (OpenAI, Anthropic, a local model server —
swap the client call, keep the shape). Same six primitives as
`template-node.md`, same file roles, idiomatic Python instead.

## File layout

```
harness_out/
├── pyproject.toml (or requirements.txt)
├── .env.example
├── README.md
└── src/
    ├── __init__.py
    ├── main.py            # thin entrypoint: task string + run_harness()
    ├── harness.py         # run_harness / run_harness_attempt / agent loop
    ├── guardrails.py       # max_iterations, max_messages -> compaction
    ├── context.py          # compact_context() — naive trim
    ├── verify.py           # verify_task() — reads the trace
    ├── recovery/
    │   └── <risk_name>.py  # one file per deterministic recovery handler
    └── tools.py             # scoped tool registry for this task only
```

## `guardrails.py`

```python
from dataclasses import dataclass

@dataclass
class Guardrails:
    max_iterations: int
    max_messages: int

def check_max_iterations(step: int, g: Guardrails) -> bool:
    return step >= g.max_iterations  # True => kill the run

def should_compact(messages: list, g: Guardrails) -> bool:
    return len(messages) >= g.max_messages
```

## `context.py`

```python
def compact_context(messages: list, keep_last: int = 2) -> list:
    system, user = messages[0], messages[1]
    return [system, user, *messages[-keep_last:]]
```

## `harness.py` — nested loop with bounded retry

```python
def run_harness(task: str, *, max_attempts, guardrails, verify, recovery_handlers):
    for attempt in range(1, max_attempts + 1):
        trace = run_harness_attempt(task, guardrails, recovery_handlers, attempt)
        result = verify(trace)
        if result.success:
            return {"success": True, "trace": trace, "attempt": attempt}
        if not result.retryable:
            return {"success": False, "trace": trace, "reason": result.reason}
    return {"success": False, "reason": "max attempts exhausted"}


def run_harness_attempt(task, guardrails, recovery_handlers, attempt):
    messages = [system_prompt(), user_prompt(task)]
    trace = []
    step = 0
    while True:
        if check_max_iterations(step, guardrails):
            trace.append({"type": "guardrail_stop", "reason": "max_iterations"})
            break
        if should_compact(messages, guardrails):
            messages = compact_context(messages)
        # Deterministic recovery handlers run BEFORE the model sees the
        # turn — if one fires, the model does NOT get called this
        # iteration; it sees the outcome on the next one (matches the
        # talk's demo: the login handler reports "harness: logged in,
        # continue" and the model picks that up on its next turn).
        handled = False
        recovery_failed = False
        for handler in recovery_handlers:
            result = handler.maybe_handle(messages, trace)
            if result is not None:
                trace.append(result)
                handled = True
                if result.get("type") == "recovery_failed":
                    recovery_failed = True
        # CRITICAL: increment step on every pass through the loop, whether
        # it was a model turn or a recovery handler — otherwise a handler
        # whose trigger never clears (e.g. a permanently missing env var)
        # spins forever, uncounted, and max_iterations never fires. Caught
        # by actually running this pattern: an earlier draft only did
        # step += 1 after call_model and OOM'd in under a second against a
        # real "always missing" trigger.
        step += 1
        if recovery_failed:
            # The handler's own action failed. Retrying immediately won't
            # help — the trigger hasn't changed — so end the attempt
            # instead of spinning on the same unresolved failure.
            break
        if handled:
            continue
        response = call_model(messages)
        trace.append({"type": "model_turn", "response": response})
        if response.get("stop"):
            break
        messages.append(response["message"])
    return trace
```

Generate `maybe_handle` so a permanently-unmet trigger (e.g. missing env
var) returns `{"type": "recovery_failed", "reason": ...}` rather than
`None` and letting the model try again against the same wall — `None`
means "not my problem this turn," not "I tried and failed."

## `verify.py`

```python
from dataclasses import dataclass

@dataclass
class VerifyResult:
    success: bool
    retryable: bool
    reason: str | None = None

def verify_task(trace: list) -> VerifyResult:
    # 1. Known failure signatures first — see risk-detection.md
    if any(e.get("type") == "guardrail_stop" for e in trace):
        return VerifyResult(False, False, "hit a guardrail before completing")
    # 2. Positive evidence of success from the trace only — never from the
    #    model's own closing statement.
    succeeded = any(
        # task-specific: a real tool-call event matching what "done" means
        False for e in trace
    )
    if succeeded:
        return VerifyResult(True, False)
    return VerifyResult(False, True, "no evidence of completion in trace")
```

## `recovery/<risk_name>.py`

```python
import os

class AuthRecovery:
    def maybe_handle(self, messages, trace):
        if not is_on_login_page():  # deterministic trigger check
            return None
        user = os.environ.get("HARNESS_USERNAME")
        password = os.environ.get("HARNESS_PASSWORD")
        if not user or not password:
            return {"type": "recovery_failed", "reason": "missing HARNESS_USERNAME/HARNESS_PASSWORD"}
        submit_login_form(user, password)  # real, deterministic action
        return {"type": "recovery_handled", "handler": "auth", "note": "logged in, continuing"}
```

`.env.example` lists variable names only. The generated README tells the
user to copy it to `.env` (or export the vars) and fill in real values —
never write real secret values into generated files.
