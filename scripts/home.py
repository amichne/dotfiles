#!/usr/bin/env -S uv run --locked --script
# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = []
# [tool.uv]
# no-build = true
# [[tool.uv.index]]
# name = "pypi"
# url = "https://pypi.org/simple"
# default = true
# ///
"""Link HOME to this checkout, fetch the pinned Zsh plugins, and check the result.

Needs no root. `link` and `check` work offline; `plugins` fetches from GitHub.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import assert_never

USAGE = """Usage: home.py link | plugins | check
  link     link HOME entries to this checkout and write the generated files
  plugins  fetch the pinned Zsh plugins into $XDG_DATA_HOME/dotfiles/zsh-plugins
  check    report entries, plugins, and commands that differ, without changing them
An existing file that is not this checkout's entry moves to <name>.before-dotfiles.
"""

BACKUP_SUFFIX = ".before-dotfiles"
WRITTEN_HEADER = "# Written by the dotfiles bootstrap (scripts/home.py); rerun it to update.\n"

# HOME entries linked to the file of the same path in the checkout.
LINKED_FILES = (
    ".zshenv",
    ".zprofile",
    ".zshrc",
    ".local/bin/dotfiles",
    ".gradle/init.d/cache-retention.init.gradle.kts",
    ".config/git/config",
    ".config/starship.toml",
    ".config/mise/config.toml",
    ".config/nvim/init.lua",
    ".config/ghostty/themes/Neon Arcade",
)
# Pi writes its own state beside these files, so each tracked file is linked on its own.
LINKED_TREES = (".pi/agent",)
GHOSTTY_CONFIG = ".config/ghostty/config.ghostty"

# Commands the shell setup and the editor need; mise or the system provides each one.
REQUIRED_COMMANDS = (
    "acli",
    "atuin",
    "bat",
    "biome",
    "codex-acp",
    "delta",
    "diffnav",
    "direnv",
    "eza",
    "fd",
    "fzf",
    "gh",
    "git",
    "gum",
    "java",
    "jq",
    "kotlinc",
    "mise",
    "node",
    "nvim",
    "rg",
    "ruff",
    "shellcheck",
    "starship",
    "ty",
    "uv",
    "wt",
    "yazi",
    "zoxide",
    "zsh",
)


class Command(Enum):
    LINK = "link"
    PLUGINS = "plugins"
    CHECK = "check"


def parse_command(argv: list[str]) -> Command | None:
    if len(argv) != 1:
        return None
    return next((command for command in Command if command.value == argv[0]), None)


@dataclass(frozen=True)
class Plugin:
    name: str
    url: str
    commit: str


# .zshrc loads the first two; it adds the third's completion functions to fpath.
PLUGINS = (
    Plugin(
        "zsh-autosuggestions",
        "https://github.com/zsh-users/zsh-autosuggestions.git",
        "e52ee8ca55bcc56a17c828767a3f98f22a68d4eb",  # v0.7.1
    ),
    Plugin(
        "zsh-syntax-highlighting",
        "https://github.com/zsh-users/zsh-syntax-highlighting.git",
        "db085e4661f6aafd24e5acb5b2e17e4dd5dddf3e",  # 0.8.0
    ),
    Plugin(
        "zsh-completions",
        "https://github.com/zsh-users/zsh-completions.git",
        "28c5bdcaf81bb89e56d0df8267d822c3b8aed9e0",  # 0.36.0
    ),
)


@dataclass(frozen=True)
class Layout:
    home: Path
    source: Path
    plugins: Path


@dataclass(frozen=True)
class Link:
    path: str


@dataclass(frozen=True)
class Written:
    path: str
    text: str


type Entry = Link | Written


@dataclass(frozen=True)
class Unchanged:
    path: str


@dataclass(frozen=True)
class Created:
    path: str


@dataclass(frozen=True)
class Rewritten:
    path: str


@dataclass(frozen=True)
class MovedAside:
    path: str
    backup: str


@dataclass(frozen=True)
class BackupOccupied:
    path: str
    backup: str


@dataclass(frozen=True)
class SourceMissing:
    path: str


type EntryOutcome = Unchanged | Created | Rewritten | MovedAside | BackupOccupied | SourceMissing


@dataclass(frozen=True)
class PluginCurrent:
    name: str


@dataclass(frozen=True)
class PluginFetched:
    name: str
    commit: str


@dataclass(frozen=True)
class PluginFetchFailed:
    name: str
    detail: str


type PluginOutcome = PluginCurrent | PluginFetched | PluginFetchFailed


@dataclass(frozen=True)
class EntryCurrent:
    path: str


@dataclass(frozen=True)
class EntryDrifted:
    path: str


@dataclass(frozen=True)
class PluginMissing:
    name: str


@dataclass(frozen=True)
class CommandFound:
    name: str


@dataclass(frozen=True)
class CommandMissing:
    name: str


type Finding = (
    EntryCurrent | EntryDrifted | PluginCurrent | PluginMissing | CommandFound | CommandMissing
)


@dataclass(frozen=True)
class MissingHome:
    pass


@dataclass(frozen=True)
class NotACheckout:
    detail: str


@dataclass(frozen=True)
class MissingGit:
    pass


type Rejected = MissingHome | NotACheckout | MissingGit


def absolute(value: str | None) -> Path | None:
    # XDG and HOME values that are empty or relative are treated as unset.
    if value is None or not value.startswith("/"):
        return None
    return Path(value)


def parse_layout(environ: Mapping[str, str], source: Path) -> Layout | Rejected:
    home = absolute(environ.get("HOME"))
    if home is None or not home.is_dir():
        return MissingHome()
    data = absolute(environ.get("XDG_DATA_HOME")) or home / ".local/share"
    return Layout(home=home, source=source, plugins=data / "dotfiles/zsh-plugins")


def git_executable() -> str | MissingGit:
    found = shutil.which("git")
    return MissingGit() if found is None else found


def tracked_files(git: str, source: Path, tree: str) -> tuple[str, ...] | NotACheckout:
    result = subprocess.run(
        [git, "-C", str(source), "ls-files", "-z", "--", tree],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode:
        return NotACheckout(result.stderr.strip())
    return tuple(sorted(name for name in result.stdout.split("\0") if name))


def ghostty_config(layout: Layout) -> str:
    return (
        WRITTEN_HEADER
        + "theme = Neon Arcade\n"
        + f"custom-shader = {layout.source / '.config/ghostty/cursor-trail.glsl'}\n"
        + "# Machine-specific Ghostty settings go in config.local beside this file.\n"
        + f"config-file = ?{layout.home / '.config/ghostty/config.local'}\n"
    )


def entries(layout: Layout, git: str) -> tuple[Entry, ...] | NotACheckout:
    linked: list[Entry] = [Link(path) for path in LINKED_FILES]
    for tree in LINKED_TREES:
        files = tracked_files(git, layout.source, tree)
        if isinstance(files, NotACheckout):
            return files
        linked.extend(Link(path) for path in files)
    return (*linked, Written(GHOSTTY_CONFIG, ghostty_config(layout)))


def occupied(path: Path) -> bool:
    return path.is_symlink() or path.exists()


def is_current(layout: Layout, entry: Entry) -> bool:
    target = layout.home / entry.path
    match entry:
        case Link(path):
            return target.is_symlink() and os.readlink(target) == str(layout.source / path)
        case Written(_, text):
            return (
                not target.is_symlink() and target.is_file() and target.read_text("utf-8") == text
            )
        case _:
            assert_never(entry)


def was_written_here(target: Path) -> bool:
    if target.is_symlink() or not target.is_file():
        return False
    with target.open("r", encoding="utf-8", errors="replace") as stream:
        return stream.readline() == WRITTEN_HEADER


def place(layout: Layout, entry: Entry) -> None:
    target = layout.home / entry.path
    target.parent.mkdir(parents=True, exist_ok=True)
    match entry:
        case Link(path):
            target.symlink_to(layout.source / path)
        case Written(_, text):
            _ = target.write_text(text, "utf-8")
        case _:
            assert_never(entry)


def apply_entry(layout: Layout, entry: Entry) -> EntryOutcome:
    target = layout.home / entry.path
    match entry:
        case Link(path):
            if not (layout.source / path).is_file():
                return SourceMissing(path)
        case Written():
            pass
        case _:
            assert_never(entry)
    if is_current(layout, entry):
        return Unchanged(entry.path)
    if not occupied(target):
        place(layout, entry)
        return Created(entry.path)
    if isinstance(entry, Written) and was_written_here(target):
        place(layout, entry)
        return Rewritten(entry.path)
    backup = target.with_name(target.name + BACKUP_SUFFIX)
    backup_name = entry.path + BACKUP_SUFFIX
    if occupied(backup):
        return BackupOccupied(entry.path, backup_name)
    _ = target.rename(backup)
    place(layout, entry)
    return MovedAside(entry.path, backup_name)


def plugin_commit(git: str, directory: Path) -> str | None:
    if not (directory / ".git").is_dir():
        return None
    result = subprocess.run(
        [git, "-C", str(directory), "rev-parse", "HEAD"],
        capture_output=True,
        text=True,
        check=False,
    )
    return result.stdout.strip() if result.returncode == 0 else None


def fetch_plugin(layout: Layout, git: str, plugin: Plugin) -> PluginOutcome:
    target = layout.plugins / plugin.name
    if plugin_commit(git, target) == plugin.commit:
        return PluginCurrent(plugin.name)
    layout.plugins.mkdir(parents=True, exist_ok=True)
    staging = Path(tempfile.mkdtemp(prefix=f".{plugin.name}-", dir=layout.plugins))
    steps = (
        ["init", "--quiet"],
        ["fetch", "--quiet", "--depth", "1", plugin.url, plugin.commit],
        ["-c", "advice.detachedHead=false", "checkout", "--quiet", "--detach", "FETCH_HEAD"],
    )
    for step in steps:
        result = subprocess.run(
            [git, "-C", str(staging), *step], capture_output=True, text=True, check=False
        )
        if result.returncode:
            shutil.rmtree(staging)
            return PluginFetchFailed(plugin.name, result.stderr.strip())
    if plugin_commit(git, staging) != plugin.commit:
        shutil.rmtree(staging)
        return PluginFetchFailed(plugin.name, f"checkout is not {plugin.commit}")
    # The plugin root belongs to this command, so a stale checkout is replaced whole.
    if occupied(target):
        if target.is_dir() and not target.is_symlink():
            shutil.rmtree(target)
        else:
            target.unlink()
    _ = staging.rename(target)
    return PluginFetched(plugin.name, plugin.commit)


def check(layout: Layout, git: str, listed: Iterable[Entry], path: str) -> tuple[Finding, ...]:
    findings: list[Finding] = [
        EntryCurrent(entry.path) if is_current(layout, entry) else EntryDrifted(entry.path)
        for entry in listed
    ]
    findings.extend(
        PluginCurrent(plugin.name)
        if plugin_commit(git, layout.plugins / plugin.name) == plugin.commit
        else PluginMissing(plugin.name)
        for plugin in PLUGINS
    )
    findings.extend(
        CommandFound(name) if shutil.which(name, path=path) else CommandMissing(name)
        for name in REQUIRED_COMMANDS
    )
    return tuple(findings)


def report_entry(outcome: EntryOutcome) -> bool:
    match outcome:
        case Unchanged():
            return True
        case Created(path):
            print(f"linked ~/{path}")
            return True
        case Rewritten(path):
            print(f"rewrote ~/{path}")
            return True
        case MovedAside(path, backup):
            print(f"linked ~/{path}; moved the previous file to ~/{backup}")
            return True
        case BackupOccupied(path, backup):
            print(
                f"home: backup-occupied: ~/{path} differs and ~/{backup} exists; "
                "merge or remove the backup, then rerun",
                file=sys.stderr,
            )
            return False
        case SourceMissing(path):
            print(f"home: source-missing: {path} is not in the checkout", file=sys.stderr)
            return False
        case _:
            assert_never(outcome)


def report_plugin(outcome: PluginOutcome) -> bool:
    match outcome:
        case PluginCurrent():
            return True
        case PluginFetched(name, commit):
            print(f"fetched {name} at {commit[:12]}")
            return True
        case PluginFetchFailed(name, detail):
            print(f"home: plugin-fetch-failed: {name}: {detail}", file=sys.stderr)
            return False
        case _:
            assert_never(outcome)


def report_finding(finding: Finding) -> bool:
    match finding:
        case EntryCurrent() | PluginCurrent() | CommandFound():
            return True
        case EntryDrifted(path):
            print(f"home: entry-drifted: ~/{path}; run home.py link", file=sys.stderr)
            return False
        case PluginMissing(name):
            print(f"home: plugin-missing: {name}; run home.py plugins", file=sys.stderr)
            return False
        case CommandMissing(name):
            print(f"home: missing-command: {name}; run mise install", file=sys.stderr)
            return False
        case _:
            assert_never(finding)


def report_rejected(rejected: Rejected) -> int:
    match rejected:
        case MissingHome():
            print("home: missing-home: set HOME to an existing absolute directory", file=sys.stderr)
            return 78
        case NotACheckout(detail):
            print(f"home: not-a-checkout: {detail}", file=sys.stderr)
            return 66
        case MissingGit():
            print("home: missing-git: install git and put it on PATH", file=sys.stderr)
            return 69
        case _:
            assert_never(rejected)


def main(argv: list[str], environ: Mapping[str, str]) -> int:
    if argv in ([], ["--help"], ["-h"], ["help"]):
        print(USAGE, end="")
        return 0
    command = parse_command(argv)
    if command is None:
        print("home: invalid-command; run home.py --help", file=sys.stderr)
        return 64
    layout = parse_layout(environ, Path(__file__).resolve().parents[1])
    if not isinstance(layout, Layout):
        return report_rejected(layout)
    git = git_executable()
    if isinstance(git, MissingGit):
        return report_rejected(git)
    listed = entries(layout, git)
    if isinstance(listed, NotACheckout):
        return report_rejected(listed)
    match command:
        case Command.LINK:
            results = [report_entry(apply_entry(layout, entry)) for entry in listed]
        case Command.PLUGINS:
            results = [report_plugin(fetch_plugin(layout, git, plugin)) for plugin in PLUGINS]
        case Command.CHECK:
            findings = check(layout, git, listed, environ.get("PATH", ""))
            results = [report_finding(finding) for finding in findings]
        case _:
            assert_never(command)
    return 0 if all(results) else 1


if __name__ == "__main__":
    try:
        raise SystemExit(main(sys.argv[1:], os.environ))
    except OSError as error:
        print(f"home: io-failed: {error.filename}: {error.strerror}", file=sys.stderr)
        raise SystemExit(74) from error
    except KeyboardInterrupt:
        raise SystemExit(130) from None
