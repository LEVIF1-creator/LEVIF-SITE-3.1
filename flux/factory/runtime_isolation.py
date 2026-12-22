"""Prepare an independent FLUX-only checkout; never touch the existing checkout or data."""
import argparse
import os
from pathlib import Path
import subprocess
import sys

REMOTE = "https://github.com/LEVIF1-creator/LEVIF-SITE-3.1.git"

def git(args, cwd=None, timeout=180):
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", GCM_INTERACTIVE="Never")
    return subprocess.run(["git", *args], cwd=cwd, env=env, check=True,
                          capture_output=True, text=True, timeout=timeout)

def verify(root):
    root = Path(root).resolve()
    if not (root / ".git").is_dir():
        raise ValueError("not a dedicated clone")
    if set(p.name for p in root.iterdir()) != {".git", "flux"}:
        raise ValueError("checkout contains non-FLUX paths")
    if not (root / "flux/factory/factory.py").is_file():
        raise ValueError("factory entry point missing")
    if git(["branch", "--show-current"], root).stdout.strip() != "main":
        raise ValueError("wrong branch")
    if git(["status", "--porcelain", "--untracked-files=all"], root).stdout.strip():
        raise ValueError("runtime checkout is not clean")
    return git(["rev-parse", "HEAD"], root).stdout.strip()

def prepare(destination, remote=REMOTE):
    root = Path(destination).resolve()
    if root.exists():
        raise FileExistsError("destination already exists; no overwrite")
    if any((p / ".git").exists() for p in root.parents):
        raise ValueError("destination must be outside existing Git checkouts")
    git(["clone", "--filter=blob:none", "--no-checkout", "--single-branch",
         "--branch", "main", "--", remote, str(root)], timeout=900)
    git(["sparse-checkout", "set", "--no-cone", "/flux/"], root, timeout=900)
    git(["checkout", "main"], root, timeout=900)
    return verify(root)

def sync(root):
    root = Path(root).resolve()
    previous = verify(root)
    try:
        git(["fetch", "--quiet", "origin", "main"], root)
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
        if verify(root) != previous:
            raise ValueError("runtime changed during failed fetch")
        return {"revision": previous, "sync": "offline_cached"}
    # Do not advance the active runtime for unrelated website changes.
    # Reject rewritten history even when the FLUX subtree happens to match.
    git(["merge-base", "--is-ancestor", previous, "FETCH_HEAD"], root)
    current_flux = git(["rev-parse", previous + ":flux"], root).stdout.strip()
    incoming_flux = git(["rev-parse", "FETCH_HEAD:flux"], root).stdout.strip()
    if current_flux == incoming_flux:
        if verify(root) != previous:
            raise ValueError("runtime changed during synchronization")
        return {"revision": previous, "sync": "unchanged"}
    git(["merge", "--ff-only", "--quiet", "FETCH_HEAD"], root, timeout=900)
    return {"revision": verify(root), "sync": "updated"}

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("operation", choices=["prepare", "verify", "sync"])
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    try:
        result = {"prepare": prepare, "verify": verify, "sync": sync}[args.operation](args.destination)
        print(result)
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        # Never echo remote credentials or Git output.
        print("FLUX runtime operation failed:", type(exc).__name__, file=sys.stderr)
        return 1
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
