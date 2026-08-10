# Reference template — Node/TypeScript

Adapt this structure when the chosen stack is Node or TypeScript, against
any OpenAI-compatible chat-completions SDK (OpenAI, Anthropic via a
compatible shim, local models via Ollama's OpenAI-compatible endpoint,
etc — swap the client, keep the shape). Mirrors the file layout from the
talk's demo repo.

## File layout

```
harness-out/
├── package.json
├── .env.example          # names only, no real secrets
├── README.md              # how to install + run this generated harness
└── src/
    ├── index.ts            # thin entrypoint: task string + call runHarness
    ├── harness.ts          # runHarness / runHarnessAttempt / agent loop
    ├── guardrails.ts       # maxIterations, maxMessages -> compaction
    ├── context.ts          # compactContext() — naive trim, swap for real summarization later
    ├── verify.ts           # verifyTask() — reads the trace, not the model's claim
    ├── recovery/
    │   └── <riskName>.ts   # one file per deterministic recovery handler
    └── tools.ts            # scoped tool registry for this task only
```

## `guardrails.ts`

```ts
export interface Guardrails {
  maxIterations: number;
  maxMessages: number;
}

export function checkMaxIterations(step: number, g: Guardrails): boolean {
  return step >= g.maxIterations; // true => kill the run
}

export function shouldCompact(messages: unknown[], g: Guardrails): boolean {
  return messages.length >= g.maxMessages;
}
```

## `context.ts`

```ts
// Naive by design — always keep system + user + last N. Good enough as a
// default; note in the generated README that smarter summarization is a
// follow-up, not a blocker.
export function compactContext(messages: any[], keepLast = 2): any[] {
  const [system, user] = messages;
  return [system, user, ...messages.slice(-keepLast)];
}
```

## `harness.ts` — nested loop with bounded retry

```ts
export async function runHarness(task: string, opts: {
  maxAttempts: number;
  guardrails: Guardrails;
  verify: (trace: any[]) => VerifyResult;
  recoveryHandlers: RecoveryHandler[];
}) {
  for (let attempt = 1; attempt <= opts.maxAttempts; attempt++) {
    const trace = await runHarnessAttempt(task, opts, attempt);
    const result = opts.verify(trace);
    if (result.success) return { success: true, trace, attempt };
    if (!result.retryable) return { success: false, trace, reason: result.reason };
    // otherwise fall through and retry with a fresh attempt, informed by
    // result.reason — pass it into the next attempt's context if useful
  }
  return { success: false, reason: "max attempts exhausted" };
}

async function runHarnessAttempt(task: string, opts: any, attempt: number) {
  const messages = [systemPrompt(), userPrompt(task)];
  const trace: any[] = [];
  let step = 0;
  while (true) {
    if (checkMaxIterations(step, opts.guardrails)) {
      trace.push({ type: "guardrail_stop", reason: "max_iterations" });
      break;
    }
    if (shouldCompact(messages, opts.guardrails)) {
      messages.splice(0, messages.length, ...compactContext(messages));
    }
    // Deterministic recovery handlers run BEFORE the model sees the turn —
    // they can short-circuit the model entirely for this step. If one
    // fires, the model does NOT get called this iteration; it sees the
    // handler's outcome on the next one (matches the talk's demo: the
    // login handler pushes "harness: logged in, continue" and the model
    // picks that up on its next turn).
    let handled = false;
    let recoveryFailed = false;
    for (const handler of opts.recoveryHandlers) {
      const result = await handler.maybeHandle({ messages, trace });
      if (result) {
        trace.push(result);
        handled = true;
        if (result.type === "recovery_failed") recoveryFailed = true;
      }
    }
    // CRITICAL: increment step on every pass through the loop, whether it
    // was a model turn or a recovery handler — otherwise a handler whose
    // trigger never clears (e.g. credentials that are permanently missing)
    // spins forever, uncounted, and max_iterations never fires. This was
    // caught by actually running this pattern, not just reading it: an
    // earlier draft skipped step++ on the handled branch and OOM'd in
    // under a second against a real "always missing" trigger.
    step++;
    if (recoveryFailed) {
      // The handler's own action failed. Retrying immediately won't help
      // — the trigger condition hasn't changed — so end the attempt
      // instead of spinning on the same unresolved failure.
      break;
    }
    if (handled) continue;

    const response = await callModel(messages);
    trace.push({ type: "model_turn", response });
    if (response.stop) break;
    messages.push(response.message);
  }
  return trace;
}
```

Generate the handler's `maybeHandle` so a permanently-unmet trigger (e.g.
missing env var) returns `{ type: "recovery_failed", reason }` rather than
returning `null` and letting the model try again against the same wall —
`null` means "not my problem this turn," not "I tried and failed."

## `verify.ts`

```ts
export interface VerifyResult { success: boolean; retryable: boolean; reason?: string; }

export function verifyTask(trace: any[]): VerifyResult {
  // 1. Check known failure signatures first — see risk-detection.md
  if (trace.some(e => e.type === "guardrail_stop")) {
    return { success: false, retryable: false, reason: "hit a guardrail before completing" };
  }
  // 2. Only THEN look for positive evidence of success in the trace —
  //    never in the model's final text message.
  const succeeded = trace.some(e => /* task-specific: a real tool-call event
    matching what "done" means for this task */ false);
  return succeeded
    ? { success: true, retryable: false }
    : { success: false, retryable: true, reason: "no evidence of completion in trace" };
}
```

## `recovery/<riskName>.ts`

```ts
export interface RecoveryHandler {
  maybeHandle(ctx: { messages: any[]; trace: any[] }): Promise<any | null>;
}

// Example shape — replace the trigger/action with the task's actual risk
// point per risk-detection.md
export const authRecovery: RecoveryHandler = {
  async maybeHandle(ctx) {
    if (!isOnLoginPage()) return null; // deterministic trigger check
    const user = process.env.HARNESS_USERNAME;
    const pass = process.env.HARNESS_PASSWORD;
    if (!user || !pass) {
      return { type: "recovery_failed", reason: "missing HARNESS_USERNAME/HARNESS_PASSWORD" };
    }
    await submitLoginForm(user, pass); // real, deterministic action
    return { type: "recovery_handled", handler: "auth", note: "logged in, continuing" };
  },
};
```

`.env.example` lists the variable names the recovery handlers need — never
the values. The generated README tells the user to copy it to `.env` and
fill in real values before running.
