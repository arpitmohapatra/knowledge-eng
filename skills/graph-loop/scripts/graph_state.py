#!/usr/bin/env python3
"""
graph_state.py — deterministic state store for the graph-loop skill.

Stdlib only. No network, no deps. State lives in .graph-loop/state.json so
init/read/write/append never costs a model call — the agent shells out to
this instead of holding run state in its own context.

Commands:
  init          --task TEXT [--dir .graph-loop] [--force]
  get           PATH                      (dot path, e.g. criteria.0.status)
  set           PATH JSON_VALUE           (JSON_VALUE parsed as JSON, else stored as string)
  add-criterion --text TEXT [--command CMD] [--verifiable true|false] [--id ID]
  set-criterion-status ID STATUS [--evidence TEXT]
  append-round  --file ROUND_JSON_FILE    (appends one entry to state["rounds"])
  dump          [--pretty]
  status                                   (one-line summary)

Exit codes: 0 on success, 1 on user/state error (missing state, bad path, etc).
"""
import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

DEFAULT_DIR = ".graph-loop"
STATE_FILE = "state.json"


def state_path(dir_arg: str) -> Path:
    return Path(dir_arg) / STATE_FILE


def load_state(dir_arg: str) -> dict:
    p = state_path(dir_arg)
    if not p.exists():
        print(f"error: no state at {p} — run 'init' first", file=sys.stderr)
        sys.exit(1)
    return json.loads(p.read_text())


def save_state(dir_arg: str, state: dict) -> None:
    p = state_path(dir_arg)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(state, indent=2))


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def cmd_init(args):
    p = state_path(args.dir)
    if p.exists() and not args.force:
        print(f"error: state already exists at {p} — pass --force to overwrite", file=sys.stderr)
        sys.exit(1)
    state = {
        "task": args.task,
        "created_at": now_iso(),
        "engine": "agent",
        "max_rounds": 5,
        "budget_tokens": None,
        "scope": {"include": [], "exclude": []},
        "constraints": [],
        "autonomy": {"edit": True, "commit": False, "destructive": False},
        "criteria": [],
        "nodes": [],
        "edges": [],
        "rounds": [],
        "status": "in_progress",
        "stop_reason": None,
    }
    save_state(args.dir, state)
    print(f"initialized {p}")


def get_path(obj, path: str):
    cur = obj
    for part in path.split("."):
        if isinstance(cur, list):
            cur = cur[int(part)]
        elif isinstance(cur, dict):
            if part not in cur:
                raise KeyError(path)
            cur = cur[part]
        else:
            raise KeyError(path)
    return cur


def set_path(obj, path: str, value):
    parts = path.split(".")
    cur = obj
    for part in parts[:-1]:
        if isinstance(cur, list):
            cur = cur[int(part)]
        else:
            cur = cur.setdefault(part, {})
    last = parts[-1]
    if isinstance(cur, list):
        cur[int(last)] = value
    else:
        cur[last] = value


def cmd_get(args):
    state = load_state(args.dir)
    try:
        val = get_path(state, args.path)
    except (KeyError, IndexError, ValueError):
        print(f"error: no such path {args.path!r}", file=sys.stderr)
        sys.exit(1)
    print(json.dumps(val, indent=2) if isinstance(val, (dict, list)) else val)


def cmd_set(args):
    state = load_state(args.dir)
    try:
        value = json.loads(args.value)
    except json.JSONDecodeError:
        value = args.value
    try:
        set_path(state, args.path, value)
    except (KeyError, IndexError, ValueError) as e:
        print(f"error: could not set {args.path!r}: {e}", file=sys.stderr)
        sys.exit(1)
    save_state(args.dir, state)
    print(f"set {args.path}")


def cmd_add_criterion(args):
    state = load_state(args.dir)
    cid = args.id or f"c{len(state['criteria']) + 1}"
    if any(c["id"] == cid for c in state["criteria"]):
        print(f"error: criterion id {cid!r} already exists", file=sys.stderr)
        sys.exit(1)
    verifiable = args.verifiable.lower() == "true" if args.verifiable else bool(args.command)
    state["criteria"].append({
        "id": cid,
        "text": args.text,
        "verifiable": verifiable,
        "command": args.command,
        "status": "pending",
        "evidence": None,
    })
    save_state(args.dir, state)
    print(f"added criterion {cid}")


def cmd_set_criterion_status(args):
    state = load_state(args.dir)
    for c in state["criteria"]:
        if c["id"] == args.id:
            c["status"] = args.status
            if args.evidence is not None:
                c["evidence"] = args.evidence
            save_state(args.dir, state)
            print(f"criterion {args.id} -> {args.status}")
            return
    print(f"error: no criterion with id {args.id!r}", file=sys.stderr)
    sys.exit(1)


def cmd_append_round(args):
    state = load_state(args.dir)
    round_data = json.loads(Path(args.file).read_text())
    round_data.setdefault("round", len(state["rounds"]) + 1)
    round_data.setdefault("timestamp", now_iso())
    state["rounds"].append(round_data)
    save_state(args.dir, state)
    print(f"appended round {round_data['round']} ({len(state['rounds'])} total)")


def cmd_dump(args):
    state = load_state(args.dir)
    print(json.dumps(state, indent=2 if args.pretty else None))


def cmd_status(args):
    state = load_state(args.dir)
    total = len(state["criteria"])
    passed = sum(1 for c in state["criteria"] if c["status"] == "passed")
    print(
        f"[{state['status']}] round {len(state['rounds'])}/{state['max_rounds']} "
        f"· criteria {passed}/{total} passed · task: {state['task'][:60]}"
    )


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dir", default=DEFAULT_DIR, help=f"state directory (default {DEFAULT_DIR})")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("init")
    p.add_argument("--task", required=True)
    p.add_argument("--force", action="store_true")
    p.set_defaults(func=cmd_init)

    p = sub.add_parser("get")
    p.add_argument("path")
    p.set_defaults(func=cmd_get)

    p = sub.add_parser("set")
    p.add_argument("path")
    p.add_argument("value")
    p.set_defaults(func=cmd_set)

    p = sub.add_parser("add-criterion")
    p.add_argument("--text", required=True)
    p.add_argument("--command", default=None)
    p.add_argument("--verifiable", default=None)
    p.add_argument("--id", default=None)
    p.set_defaults(func=cmd_add_criterion)

    p = sub.add_parser("set-criterion-status")
    p.add_argument("id")
    p.add_argument("status", choices=["pending", "passed", "failed", "skipped"])
    p.add_argument("--evidence", default=None)
    p.set_defaults(func=cmd_set_criterion_status)

    p = sub.add_parser("append-round")
    p.add_argument("--file", required=True)
    p.set_defaults(func=cmd_append_round)

    p = sub.add_parser("dump")
    p.add_argument("--pretty", action="store_true")
    p.set_defaults(func=cmd_dump)

    p = sub.add_parser("status")
    p.set_defaults(func=cmd_status)

    args = ap.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
