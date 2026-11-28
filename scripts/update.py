"""Fast-forward the ordinary checkout from origin/main and reapply its layer."""

from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, cast

Reason = Literal[
    "invalid-arguments",
    "not-source-root",
    "not-main",
    "local-changes",
    "diverged",
    "git-failed",
    "install-failed",
]

USAGE = "Usage: dotfiles update [--apply]\n"


@dataclass(frozen=True)
class Rejected:
    reason: Reason
    detail: str = ""
    status: int = 65

    def message(self) -> str:
        suffix = f":{self.detail}" if self.detail else ""
        return f"dotfiles: {self.reason}{suffix}"


@dataclass(frozen=True)
class Checkout:
    root: Path
    env: dict[str, str]

    def git(self, *args: str) -> str | Rejected:
        result = subprocess.run(
            ["git", "-c", "core.hooksPath=/dev/null", "-C", str(self.root), *args],
            env={**self.env, "GIT_TERMINAL_PROMPT": "0"},
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            check=False,
        )
        if result.returncode:
            # Git owns its diagnostics. Report only the stage and status.
            return Rejected("git-failed", args[0], result.returncode)
        return result.stdout.strip()

    def install(self, *args: str) -> dict[str, object] | Rejected:
        # Run the installer from the updated revision, not the code that started the update.
        result = subprocess.run(
            ["uv", "run", "--locked", "--script", str(self.root / "scripts/install.py"), *args],
            env=self.env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            text=True,
            check=False,
        )
        if result.returncode:
            return Rejected("install-failed", str(result.returncode), result.returncode)
        try:
            report: object = json.loads(result.stdout)
        except ValueError:
            return Rejected("install-failed", "report")
        if not isinstance(report, dict):
            return Rejected("install-failed", "report")
        return cast(dict[str, object], report)


def parse(argv: list[str]) -> bool | Rejected:
    match argv:
        case []:
            return False
        case ["--apply"]:
            return True
        case _:
            return Rejected("invalid-arguments", status=64)


def run(checkout: Checkout, apply: bool) -> dict[str, object] | Rejected:
    top = checkout.git("rev-parse", "--show-toplevel")
    if isinstance(top, Rejected):
        return top
    if Path(top).resolve() != checkout.root:
        return Rejected("not-source-root")
    branch = checkout.git("symbolic-ref", "--quiet", "--short", "HEAD")
    if isinstance(branch, Rejected) or branch != "main":
        return Rejected("not-main")
    changes = checkout.git("status", "--porcelain", "--untracked-files=normal")
    if isinstance(changes, Rejected):
        return changes
    if changes:
        return Rejected("local-changes")
    fetched = checkout.git("fetch", "--quiet", "origin", "main")
    if isinstance(fetched, Rejected):
        return fetched
    head = checkout.git("rev-parse", "HEAD")
    target = checkout.git("rev-parse", "refs/remotes/origin/main")
    if isinstance(head, Rejected):
        return head
    if isinstance(target, Rejected):
        return target
    ancestor = checkout.git("merge-base", "--is-ancestor", head, target)
    if isinstance(ancestor, Rejected):
        return Rejected("diverged") if ancestor.status == 1 else ancestor
    behind = checkout.git("rev-list", "--count", f"{head}..{target}")
    if isinstance(behind, Rejected):
        return behind
    report: dict[str, object] = {"from": head, "to": target, "commits": int(behind)}
    if not apply:
        return {"status": "planned", **report}
    if head != target:
        merged = checkout.git("merge", "--ff-only", "--quiet", target)
        if isinstance(merged, Rejected):
            return merged
    plan = checkout.install("--layered")
    if isinstance(plan, Rejected):
        return plan
    plan_id = plan.get("planId")
    if not isinstance(plan_id, str):
        return Rejected("install-failed", "report")
    installed = checkout.install("--layered", "--apply", "--expected-plan", plan_id)
    if isinstance(installed, Rejected):
        return installed
    return {"status": "updated", **report, "install": installed}
