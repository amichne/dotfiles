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

Needs no root. `link` and `check` work offline; `plugins` and `pi` fetch dependencies.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import assert_never, cast

USAGE = """Usage: home.py link | plugins | pi | check
  link     link HOME entries to this checkout, write the generated files,
           and merge the checkout's keys into the merged settings files
  plugins  fetch the pinned Zsh plugins into $XDG_DATA_HOME/dotfiles/zsh-plugins
  pi       restore only Pi files and install the Pi integrations (requires network access)
  check    report entries, plugins, and commands that differ, without changing them
An existing file that is not this checkout's entry moves to <name>.before-dotfiles.
A merged settings file keeps every key the checkout does not own and is never moved aside.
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
    # The commit template comes before the file that tells Git to use it.
    ".config/git/message",
    ".config/git/message.config",
    ".config/git/config",
    ".config/pull-requests/feature.md",
    ".config/pull-requests/fix.md",
    ".config/pull-requests/performance.md",
    ".config/pull-requests/refactor.md",
    ".claude/rules/pull-requests-and-commits.md",
    ".config/starship.toml",
    ".config/mise/config.toml",
    ".config/nvim/init.lua",
    ".config/ghostty/themes/Neon Arcade",
)
# Pi writes its own state beside these files, so each tracked file is linked on its own.
LINKED_TREES = (".pi/agent",)
GHOSTTY_CONFIG = ".config/ghostty/config.ghostty"
# Both agents rewrite their settings. Own only the top-level keys in each fragment.
MERGED_FILES = (
    (".claude/settings.json", ".config/claude/settings.json"),
    (".pi/agent/settings.json", ".config/pi/settings.json"),
)

SLOPSENTRAL_VERSION = "4.0.54"
SLOPSENTRAL_SHA256 = "f092db2055deddd5aeffa7aca97fd991f733fa611343bdffa2b9cfd253c2b8ef"
PI_CLAUDE_CODE = (
    "git:github.com/earendil-works/pi-claude-code@53f46bb5f05ac97c01f077b5bc7b6bb765ce415f"
)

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
    PI = "pi"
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


type JsonObject = dict[str, object]


@dataclass(frozen=True)
class Merged:
    path: str
    source: str
    owned: JsonObject


type Entry = Link | Written | Merged


@dataclass(frozen=True)
class FragmentMissing:
    pass


@dataclass(frozen=True)
class InvalidJson:
    detail: str


@dataclass(frozen=True)
class NotAnObject:
    pass


@dataclass(frozen=True)
class NotARegularFile:
    pass


@dataclass(frozen=True)
class Absent:
    pass


type JsonFailure = InvalidJson | NotAnObject
type FragmentFailure = FragmentMissing | JsonFailure
type TargetFailure = NotARegularFile | JsonFailure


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


@dataclass(frozen=True)
class KeysMerged:
    path: str


@dataclass(frozen=True)
class MergeTargetInvalid:
    path: str
    failure: TargetFailure


type EntryOutcome = (
    Unchanged
    | Created
    | Rewritten
    | MovedAside
    | BackupOccupied
    | SourceMissing
    | KeysMerged
    | MergeTargetInvalid
)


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


@dataclass(frozen=True)
class InvalidFragment:
    path: str
    failure: FragmentFailure


type Rejected = MissingHome | NotACheckout | MissingGit | InvalidFragment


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


def parse_object(text: str) -> JsonObject | JsonFailure:
    try:
        value: object = json.loads(text)
    except json.JSONDecodeError as error:
        return InvalidJson(f"line {error.lineno} column {error.colno}: {error.msg}")
    if not isinstance(value, dict):
        return NotAnObject()
    return cast(JsonObject, value)


def read_fragment(source: Path) -> JsonObject | FragmentFailure:
    if not source.is_file():
        return FragmentMissing()
    return parse_object(source.read_text("utf-8"))


def read_target(target: Path) -> JsonObject | Absent | TargetFailure:
    if not occupied(target):
        return Absent()
    if target.is_symlink() or not target.is_file():
        return NotARegularFile()
    return parse_object(target.read_text("utf-8"))


def owns_current(current: JsonObject, owned: JsonObject) -> bool:
    return all(key in current and current[key] == value for key, value in owned.items())


def entries(layout: Layout, git: str) -> tuple[Entry, ...] | NotACheckout | InvalidFragment:
    listed: list[Entry] = [Link(path) for path in LINKED_FILES]
    for tree in LINKED_TREES:
        files = tracked_files(git, layout.source, tree)
        if isinstance(files, NotACheckout):
            return files
        listed.extend(Link(path) for path in files)
    listed.append(Written(GHOSTTY_CONFIG, ghostty_config(layout)))
    for path, source in MERGED_FILES:
        owned = read_fragment(layout.source / source)
        match owned:
            case dict():
                listed.append(Merged(path, source, owned))
            case FragmentMissing() | InvalidJson() | NotAnObject():
                return InvalidFragment(source, owned)
            case _:
                assert_never(owned)
    return tuple(listed)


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
        case Merged(_, _, owned):
            current = read_target(target)
            return isinstance(current, dict) and owns_current(current, owned)
        case _:
            assert_never(entry)


def was_written_here(target: Path) -> bool:
    if target.is_symlink() or not target.is_file():
        return False
    with target.open("r", encoding="utf-8", errors="replace") as stream:
        return stream.readline() == WRITTEN_HEADER


def place(layout: Layout, entry: Link | Written) -> None:
    target = layout.home / entry.path
    target.parent.mkdir(parents=True, exist_ok=True)
    match entry:
        case Link(path):
            target.symlink_to(layout.source / path)
        case Written(_, text):
            _ = target.write_text(text, "utf-8")
        case _:
            assert_never(entry)


def write_atomically(target: Path, text: str, mode: int) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    descriptor, name = tempfile.mkstemp(prefix=f".{target.name}.", dir=target.parent)
    staging = Path(name)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            _ = stream.write(text)
        staging.chmod(mode)
        _ = staging.replace(target)
    except BaseException:
        staging.unlink(missing_ok=True)
        raise


def merged_text(current: JsonObject, owned: JsonObject) -> str:
    return json.dumps({**current, **owned}, indent=2, ensure_ascii=False) + "\n"


def merge_entry(layout: Layout, entry: Merged) -> EntryOutcome:
    target = layout.home / entry.path
    current = read_target(target)
    match current:
        case Absent():
            write_atomically(target, merged_text({}, entry.owned), 0o600)
            return KeysMerged(entry.path)
        case dict():
            if owns_current(current, entry.owned):
                return Unchanged(entry.path)
            mode = stat.S_IMODE(target.stat().st_mode)
            write_atomically(target, merged_text(current, entry.owned), mode)
            return KeysMerged(entry.path)
        case NotARegularFile() | InvalidJson() | NotAnObject():
            return MergeTargetInvalid(entry.path, current)
        case _:
            assert_never(current)


def apply_entry(layout: Layout, entry: Entry) -> EntryOutcome:
    match entry:
        case Merged():
            return merge_entry(layout, entry)
        case Link() | Written():
            return replace_entry(layout, entry)
        case _:
            assert_never(entry)


def replace_entry(layout: Layout, entry: Link | Written) -> EntryOutcome:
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
        case KeysMerged(path):
            print(f"merged the checkout's keys into ~/{path}")
            return True
        case MergeTargetInvalid(path, failure):
            print(
                f"home: merge-target-invalid: ~/{path} {describe(failure)}; "
                "repair or remove it, then rerun",
                file=sys.stderr,
            )
            return False
        case _:
            assert_never(outcome)


def describe(failure: FragmentFailure | TargetFailure) -> str:
    match failure:
        case FragmentMissing():
            return "is not in the checkout"
        case InvalidJson(detail):
            return f"is not valid JSON ({detail})"
        case NotAnObject():
            return "is not a JSON object"
        case NotARegularFile():
            return "is not a regular file"
        case _:
            assert_never(failure)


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
        case InvalidFragment(path, failure):
            print(f"home: invalid-fragment: {path} {describe(failure)}", file=sys.stderr)
            return 65
        case _:
            assert_never(rejected)


def restore_pi(layout: Layout, listed: Iterable[Entry], environ: Mapping[str, str]) -> int:
    agent = layout.home / ".pi/agent"
    override = environ.get("PI_CODING_AGENT_DIR")
    if override is not None and Path(override) != agent:
        print("home: pi-directory-conflict: unset PI_CODING_AGENT_DIR", file=sys.stderr)
        return 78
    for tool in ("curl", "node", "pi", "wt", "kast"):
        if not shutil.which(tool):
            print(f"home: missing-command: install {tool} and put it on PATH", file=sys.stderr)
            return 69

    url = (
        "https://github.com/amichne/slopsentral/releases/download/"
        f"slopsentral-v{SLOPSENTRAL_VERSION}/setup-pi.mts"
    )
    download = subprocess.run(
        ["curl", "-q", "-fsSL", "--proto", "=https", "--max-time", "120", url],
        stdout=subprocess.PIPE,
        check=False,
    )
    if download.returncode:
        return download.returncode
    if hashlib.sha256(download.stdout).hexdigest() != SLOPSENTRAL_SHA256:
        print("home: pi-installer-mismatch: check the Slopsentral release", file=sys.stderr)
        return 65

    for entry in listed:
        if entry.path.startswith(".pi/agent/") and not report_entry(apply_entry(layout, entry)):
            return 1

    # Slopsentral records the working directory for recovery and can migrate project files.
    scope = agent / "dotfiles-setup"
    scope.mkdir(mode=0o700, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="dotfiles-pi-") as directory:
        installer = Path(directory) / "setup-pi.mts"
        _ = installer.write_bytes(download.stdout)
        for command in (
            ["node", str(installer), "--version", SLOPSENTRAL_VERSION],
            ["pi", "install", PI_CLAUDE_CODE, "--no-approve"],
            ["kast", "agent", "install", "pi"],
            ["wt", "config", "plugins", "pi", "install", "--yes"],
        ):
            result = subprocess.run(command, cwd=scope, check=False)
            if result.returncode:
                print(f"home: pi-setup-failed: {command[0]}", file=sys.stderr)
                return result.returncode
    return 0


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
    if isinstance(listed, NotACheckout | InvalidFragment):
        return report_rejected(listed)
    match command:
        case Command.LINK:
            results = [report_entry(apply_entry(layout, entry)) for entry in listed]
        case Command.PLUGINS:
            results = [report_plugin(fetch_plugin(layout, git, plugin)) for plugin in PLUGINS]
        case Command.PI:
            return restore_pi(layout, listed, environ)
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
