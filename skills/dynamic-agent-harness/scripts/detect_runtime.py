#!/usr/bin/env python3
"""
detect_runtime.py — stdlib-only recon helper for dynamic-agent-harness.

Scans PATH for common language runtimes and package managers, and looks
at the target directory for manifest files that suggest an existing stack.
Used in phase 1 (recon) to make a smart default suggestion when asking the
language/runtime question, and in phase 5 (sanity-run) to decide whether
the generated harness can actually be installed and run locally.

This never picks the stack for you — dynamic-agent-harness always asks —
it only tells you what's available so the question can offer a sane
default and the sanity-run step can fail fast with a clear reason instead
of a confusing shell error.

Usage:
  detect_runtime.py [DIR]   # DIR defaults to '.'

Prints JSON:
{
  "runtimes": {"node": "v20.11.0", "python3": "Python 3.12.1", ...},
  "package_managers": ["npm", "pip"],
  "manifests": ["package.json"],
  "suggested_stack": "node"   # or null if nothing found
}
"""
import json
import shutil
import subprocess
import sys
from pathlib import Path

RUNTIME_VERSION_FLAGS = {
    "node": ["node", "--version"],
    "python3": ["python3", "--version"],
    "deno": ["deno", "--version"],
    "bun": ["bun", "--version"],
    "go": ["go", "version"],
    "ruby": ["ruby", "--version"],
    "java": ["java", "--version"],
}

PACKAGE_MANAGERS = ["npm", "pnpm", "yarn", "pip", "pip3", "poetry", "uv", "cargo", "go", "bundle"]

MANIFEST_TO_STACK = {
    "package.json": "node",
    "pyproject.toml": "python3",
    "requirements.txt": "python3",
    "go.mod": "go",
    "Cargo.toml": "rust",
    "Gemfile": "ruby",
    "deno.json": "deno",
}


def probe_version(cmd):
    exe = shutil.which(cmd[0])
    if not exe:
        return None
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=5)
        if proc.returncode != 0:
            return None
        out = (proc.stdout or proc.stderr or "").strip().splitlines()
        return out[0] if out else "unknown version"
    except (subprocess.TimeoutExpired, OSError):
        return None


def main():
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(".")

    runtimes = {}
    for name, cmd in RUNTIME_VERSION_FLAGS.items():
        v = probe_version(cmd)
        if v:
            runtimes[name] = v

    package_managers = [pm for pm in PACKAGE_MANAGERS if shutil.which(pm)]

    manifests = [m for m in MANIFEST_TO_STACK if (target / m).exists()]
    suggested_stack = MANIFEST_TO_STACK[manifests[0]] if manifests else (
        "node" if "node" in runtimes else ("python3" if "python3" in runtimes else None)
    )

    print(json.dumps({
        "runtimes": runtimes,
        "package_managers": package_managers,
        "manifests": manifests,
        "suggested_stack": suggested_stack,
    }, indent=2))


if __name__ == "__main__":
    main()
