#!/usr/bin/env python3
"""
verify.py — the hard gate for the graph-loop skill.

Runs every shell-verifiable criterion in .graph-loop/state.json as a real
subprocess, captures exit code + output, and writes .graph-loop/verdict.json.
This is the one place in the loop that cannot lie: a criterion is "passed"
only if its command actually exited 0.

Trust model: commands come from .graph-loop/state.json, which the graph-loop
skill itself writes from criteria the user approved in phase 3 — same trust
boundary as a Makefile or a package.json "scripts" entry, not untrusted
external input. Run this only against state you (or your agent session)
generated; don't point --dir at a state file from an untrusted source.
verdict.json stores captured command output verbatim — avoid criteria
commands that print secrets, and keep .graph-loop/ out of version control
(see .gitignore).

Usage:
  verify.py [--dir .graph-loop] [--timeout 120]

Exit code: 0 if every verifiable criterion passed, 1 otherwise (or if state
is missing). Non-verifiable criteria (no command) are reported as "manual"
and do not affect the exit code — those are judged by the agent/panel, not
this script.
"""
import argparse
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

MAX_TAIL_CHARS = 4000


def tail(text: str, limit: int = MAX_TAIL_CHARS) -> str:
    return text if len(text) <= limit else "...(truncated)...\n" + text[-limit:]


def run_criterion(c: dict, timeout: int) -> dict:
    if not c.get("verifiable") or not c.get("command"):
        return {
            "id": c["id"],
            "text": c["text"],
            "mode": "manual",
            "passed": None,
            "exit_code": None,
            "output_tail": None,
        }
    try:
        proc = subprocess.run(
            c["command"],
            shell=True,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        output = (proc.stdout or "") + (proc.stderr or "")
        return {
            "id": c["id"],
            "text": c["text"],
            "mode": "shell",
            "command": c["command"],
            "passed": proc.returncode == 0,
            "exit_code": proc.returncode,
            "output_tail": tail(output),
        }
    except subprocess.TimeoutExpired:
        return {
            "id": c["id"],
            "text": c["text"],
            "mode": "shell",
            "command": c["command"],
            "passed": False,
            "exit_code": None,
            "output_tail": f"TIMEOUT after {timeout}s",
        }
    except OSError as e:
        return {
            "id": c["id"],
            "text": c["text"],
            "mode": "shell",
            "command": c["command"],
            "passed": False,
            "exit_code": None,
            "output_tail": f"error launching command: {e}",
        }


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dir", default=".graph-loop")
    ap.add_argument("--timeout", type=int, default=120)
    args = ap.parse_args()

    state_file = Path(args.dir) / "state.json"
    if not state_file.exists():
        print(f"error: no state at {state_file} — run graph_state.py init first", file=sys.stderr)
        sys.exit(1)

    state = json.loads(state_file.read_text())
    criteria = state.get("criteria", [])
    if not criteria:
        print("error: state has no criteria to verify", file=sys.stderr)
        sys.exit(1)

    results = [run_criterion(c, args.timeout) for c in criteria]
    verifiable_results = [r for r in results if r["mode"] == "shell"]
    hard_gate_passed = all(r["passed"] for r in verifiable_results) if verifiable_results else True

    verdict = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "results": results,
        "verifiable_count": len(verifiable_results),
        "verifiable_passed": sum(1 for r in verifiable_results if r["passed"]),
        "manual_count": len(results) - len(verifiable_results),
        "hard_gate_passed": hard_gate_passed,
    }

    out_file = Path(args.dir) / "verdict.json"
    out_file.write_text(json.dumps(verdict, indent=2))

    for r in results:
        if r["mode"] == "manual":
            print(f"MANUAL  {r['id']}: {r['text']}")
        else:
            status = "PASS" if r["passed"] else "FAIL"
            print(f"{status:6}  {r['id']}: {r['text']}  ({r['command']})")

    print(f"\n{verdict['verifiable_passed']}/{verdict['verifiable_count']} verifiable criteria passed"
          f" · {verdict['manual_count']} manual criteria need judgment")
    print(f"verdict written to {out_file}")

    sys.exit(0 if hard_gate_passed else 1)


if __name__ == "__main__":
    main()
