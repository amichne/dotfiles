from __future__ import annotations

import json
import os
import stat
import subprocess
from dataclasses import dataclass
from pathlib import Path

import pytest

from .conftest import ROOT, Home

SCRIPT = ROOT / "scripts/home.py"
BACKUP = ".before-dotfiles"


@dataclass(frozen=True)
class EmptyHome:
    path: Path
    env: dict[str, str]

    def run(self, *arguments: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["uv", "run", "--locked", "--script", str(SCRIPT), *arguments],
            cwd=self.path,
            env=self.env,
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )


@pytest.fixture
def empty(home: Home, tmp_path: Path) -> EmptyHome:
    # A HOME with no dotfiles in it; the links point at this checkout.
    path = tmp_path / "empty home"
    path.mkdir()
    env = {
        **home.env,
        "HOME": str(path),
        "XDG_DATA_HOME": str(path / ".local/share"),
    }
    return EmptyHome(path, env)


def test_link_creates_each_entry_and_is_idempotent(empty: EmptyHome) -> None:
    first = empty.run("link")
    assert first.returncode == 0, first.stderr
    for name in (
        ".zshrc",
        ".config/git/config",
        ".config/git/message",
        ".config/git/message.config",
        ".config/mise/config.toml",
        ".config/pull-requests/feature.md",
        ".config/pull-requests/fix.md",
        ".config/pull-requests/performance.md",
        ".config/pull-requests/refactor.md",
        ".claude/rules/pull-requests-and-commits.md",
        ".local/bin/dotfiles",
    ):
        assert os.readlink(empty.path / name) == str(ROOT / name)
    assert os.readlink(empty.path / ".pi/agent/deepen.md") == str(ROOT / ".pi/agent/deepen.md")
    assert "linked ~/.zshrc" in first.stdout
    second = empty.run("link")
    assert second.returncode == 0, second.stderr
    assert second.stdout == ""


def test_ghostty_config_names_this_checkout_and_the_local_file(empty: EmptyHome) -> None:
    assert empty.run("link").returncode == 0
    config = (empty.path / ".config/ghostty/config.ghostty").read_text()
    assert f"custom-shader = {ROOT / '.config/ghostty/cursor-trail.glsl'}" in config
    assert f"config-file = ?{empty.path / '.config/ghostty/config.local'}" in config
    # A file this command wrote is rewritten in place, without a backup.
    target = empty.path / ".config/ghostty/config.ghostty"
    _ = target.write_text(config.splitlines(keepends=True)[0] + "theme = old\n")
    result = empty.run("link")
    assert result.returncode == 0, result.stderr
    assert "rewrote ~/.config/ghostty/config.ghostty" in result.stdout
    assert target.read_text() == config
    assert not (target.parent / f"config.ghostty{BACKUP}").exists()


def test_link_moves_an_existing_file_aside(empty: EmptyHome) -> None:
    _ = (empty.path / ".zshrc").write_text("personal\n")
    result = empty.run("link")
    assert result.returncode == 0, result.stderr
    assert f"moved the previous file to ~/.zshrc{BACKUP}" in result.stdout
    assert (empty.path / f".zshrc{BACKUP}").read_text() == "personal\n"
    assert os.readlink(empty.path / ".zshrc") == str(ROOT / ".zshrc")


def test_link_keeps_both_files_when_the_backup_exists(empty: EmptyHome) -> None:
    _ = (empty.path / ".zshrc").write_text("current\n")
    _ = (empty.path / f".zshrc{BACKUP}").write_text("older\n")
    result = empty.run("link")
    assert result.returncode == 1
    assert f"backup-occupied: ~/.zshrc differs and ~/.zshrc{BACKUP} exists" in result.stderr
    assert (empty.path / ".zshrc").read_text() == "current\n"
    assert (empty.path / f".zshrc{BACKUP}").read_text() == "older\n"
    # The other entries are still linked.
    assert os.readlink(empty.path / ".zshenv") == str(ROOT / ".zshenv")


def test_check_reports_drift_plugins_and_commands_without_changing_home(
    empty: EmptyHome,
) -> None:
    assert empty.run("link").returncode == 0
    (empty.path / ".zprofile").unlink()
    _ = (empty.path / ".zprofile").write_text("edited\n")
    result = empty.run("check")
    assert result.returncode == 1
    assert "entry-drifted: ~/.zprofile" in result.stderr
    assert "plugin-missing: zsh-autosuggestions" in result.stderr
    assert "missing-command: starship" in result.stderr
    assert "entry-drifted: ~/.zshrc" not in result.stderr
    assert (empty.path / ".zprofile").read_text() == "edited\n"


def test_named_failures_for_usage_and_environment(empty: EmptyHome) -> None:
    result = empty.run("unknown")
    assert result.returncode == 64
    assert "invalid-command" in result.stderr
    empty.env["HOME"] = "relative"
    result = empty.run("link")
    assert result.returncode == 78
    assert "missing-home" in result.stderr


def test_pi_settings_preserve_local_registrations(empty: EmptyHome) -> None:
    target = empty.path / ".pi/agent/settings.json"
    first = empty.run("link")
    assert first.returncode == 0, first.stderr
    assert target.is_file(), "missing portable Pi settings"
    assert not target.is_symlink()
    assert stat.S_IMODE(target.stat().st_mode) == 0o600
    defaults = json.loads(target.read_text())
    assert defaults["defaultProvider"] == "openai-codex"
    assert defaults["defaultModel"] == "gpt-6.3-astra"
    assert defaults["defaultThinkingLevel"] == "high"
    assert defaults["enableInstallTelemetry"] is False
    local: dict[str, object] = {
        "packages": ["./local", {"source": "npm:example", "skills": []}],
        "extensions": ["./private.ts"],
        "themes": ["./private.json"],
        "lastChangelogVersion": "local",
    }
    assert defaults.keys().isdisjoint(local)
    edited = {**defaults, **local, "theme": "changed"}
    _ = target.write_text(json.dumps(edited))
    assert "entry-drifted: ~/.pi/agent/settings.json" in empty.run("check").stderr
    assert empty.run("link").returncode == 0
    assert json.loads(target.read_text()) == {**defaults, **local}
    assert empty.run("link").stdout == ""
    assert "entry-drifted: ~/.pi/agent/settings.json" not in empty.run("check").stderr


def test_pi_setup_rejects_unverified_installer(empty: EmptyHome, tmp_path: Path) -> None:
    tools = tmp_path / "fake tools"
    tools.mkdir()
    for name in ("pi", "kast", "wt", "node"):
        tool = tools / name
        _ = tool.write_text('#!/bin/sh\ntouch "$HOME/unexpected"\n')
        tool.chmod(0o755)
    curl = tools / "curl"
    _ = curl.write_text("#!/bin/sh\nprintf 'unexpected release'\n")
    curl.chmod(0o755)
    empty.env["PATH"] = f"{tools}:{empty.env['PATH']}"
    result = empty.run("pi")
    assert "pi-installer-mismatch" in result.stderr
    assert result.returncode == 65
    assert not (empty.path / "unexpected").exists()
    assert not (empty.path / ".pi").exists()


def test_pi_setup_rejects_split_agent_directories(empty: EmptyHome) -> None:
    empty.env["PI_CODING_AGENT_DIR"] = str(empty.path / "other")
    result = empty.run("pi")
    assert result.returncode == 78
    assert "pi-directory-conflict" in result.stderr
    assert not (empty.path / ".pi").exists()


def test_link_merges_only_the_owned_claude_settings_keys(empty: EmptyHome) -> None:
    owned = json.loads((ROOT / ".config/claude/settings.json").read_text())
    target = empty.path / ".claude/settings.json"
    # A missing settings file is created private to the user.
    result = empty.run("link")
    assert result.returncode == 0, result.stderr
    assert "merged the checkout's keys into ~/.claude/settings.json" in result.stdout
    assert json.loads(target.read_text()) == owned
    assert stat.S_IMODE(target.stat().st_mode) == 0o600
    # Keys the checkout does not own survive, and an owned key is restored.
    _ = target.write_text(json.dumps({"model": "private", **{key: "stale" for key in owned}}))
    target.chmod(0o640)
    result = empty.run("link")
    assert result.returncode == 0, result.stderr
    assert json.loads(target.read_text()) == {"model": "private", **owned}
    assert stat.S_IMODE(target.stat().st_mode) == 0o640
    assert not (target.parent / f"settings.json{BACKUP}").exists()
    assert empty.run("link").stdout == ""
    assert "entry-drifted: ~/.claude/settings.json" not in empty.run("check").stderr


def test_link_leaves_invalid_claude_settings_alone(empty: EmptyHome) -> None:
    target = empty.path / ".claude/settings.json"
    target.parent.mkdir()
    _ = target.write_text("{ not json")
    result = empty.run("link")
    assert result.returncode == 1
    assert "merge-target-invalid: ~/.claude/settings.json is not valid JSON" in result.stderr
    assert target.read_text() == "{ not json"
    # The other entries are still linked.
    assert os.readlink(empty.path / ".zshenv") == str(ROOT / ".zshenv")
    assert "entry-drifted: ~/.claude/settings.json" in empty.run("check").stderr
