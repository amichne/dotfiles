from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass
from pathlib import Path

import pytest

from .conftest import Home, commit, git


@dataclass(frozen=True)
class Checkout:
    home: Home
    source: Path
    upstream: Path

    def update(self, *args: str) -> subprocess.CompletedProcess[str]:
        return self.home.run(str(self.source / ".local/bin/dotfiles"), "update", *args)

    def publish(self, name: str) -> str:
        # The public inventory denies unknown paths, so change a tracked file.
        with (self.upstream / "Brewfile.development").open("a") as tracked:
            _ = tracked.write(f"# {name}\n")
        revision = commit(self.home, self.upstream, f"Publish {name}")
        assert git(self.home, self.upstream, "push", "--quiet", "origin", "main").returncode == 0
        return revision


@pytest.fixture
def checkout(home: Home, public_files: tuple[tuple[str, bytes, int], ...]) -> Checkout:
    path = home.path.parent / "update home"
    path.mkdir()
    env = home.env | {"HOME": str(path)}
    for key in ("ZDOTDIR", "XDG_CONFIG_HOME", "XDG_STATE_HOME", "XDG_DATA_HOME", "XDG_CACHE_HOME"):
        del env[key]
    clean = Home(path, home.tools, env)
    upstream = path.parent / "upstream"
    upstream.mkdir()
    for name, contents, mode in public_files:
        file = upstream / name
        file.parent.mkdir(parents=True, exist_ok=True)
        _ = file.write_bytes(contents)
        file.chmod(mode)
    assert git(clean, upstream, "init", "--quiet", "--initial-branch=main").returncode == 0
    _ = commit(clean, upstream, "Public source")
    origin = path.parent / "origin.git"
    bare = clean.run("/usr/bin/git", "clone", "--quiet", "--bare", str(upstream), str(origin))
    assert bare.returncode == 0, bare.stderr
    assert git(clean, upstream, "remote", "add", "origin", str(origin)).returncode == 0
    source = path / "dotfiles"
    cloned = clean.run("/usr/bin/git", "clone", "--quiet", str(origin), str(source))
    assert cloned.returncode == 0, cloned.stderr
    return Checkout(clean, source, upstream)


def test_preview_reports_commits_without_changing_the_checkout(checkout: Checkout) -> None:
    before = git(checkout.home, checkout.source, "rev-parse", "HEAD").stdout.strip()
    published = checkout.publish("next.txt")
    result = checkout.update()
    assert result.returncode == 0, result.stderr
    expected = {"status": "planned", "from": before, "to": published, "commits": 1}
    assert json.loads(result.stdout) == expected
    assert git(checkout.home, checkout.source, "rev-parse", "HEAD").stdout.strip() == before
    assert not (checkout.home.path / ".local/bin/dotfiles").exists()


def test_apply_fast_forwards_and_installs_the_command_link(checkout: Checkout) -> None:
    published = checkout.publish("next.txt")
    result = checkout.update("--apply")
    assert result.returncode == 0, result.stderr
    report = json.loads(result.stdout)
    assert report["status"] == "updated" and report["to"] == published
    assert report["install"]["status"] == "installed"
    assert git(checkout.home, checkout.source, "rev-parse", "HEAD").stdout.strip() == published
    command = checkout.home.path / ".local/bin/dotfiles"
    assert command.readlink() == checkout.source / ".local/bin/dotfiles"
    assert (checkout.home.path / "AGENTS.md").readlink() == checkout.source / "AGENTS.md"
    # The installed link resolves to its checkout.
    current = checkout.home.run(str(command), "update")
    assert current.returncode == 0, current.stderr
    assert json.loads(current.stdout)["commits"] == 0
    again = checkout.update("--apply")
    assert again.returncode == 0, again.stderr
    assert json.loads(again.stdout)["install"]["changes"] == []


def test_local_changes_stop_before_fetch(checkout: Checkout) -> None:
    published = checkout.publish("next.txt")
    with (checkout.source / "Brewfile").open("a") as tracked:
        _ = tracked.write("# unsaved\n")
    result = checkout.update("--apply")
    assert result.returncode == 65
    assert result.stderr.strip() == "dotfiles: local-changes"
    remote = git(checkout.home, checkout.source, "rev-parse", "refs/remotes/origin/main").stdout
    assert remote.strip() != published


def test_other_branch_stops(checkout: Checkout) -> None:
    assert git(checkout.home, checkout.source, "switch", "--quiet", "-c", "topic").returncode == 0
    result = checkout.update("--apply")
    assert result.returncode == 65
    assert result.stderr.strip() == "dotfiles: not-main"


def test_diverged_checkout_stops_without_merging(checkout: Checkout) -> None:
    _ = checkout.publish("next.txt")
    with (checkout.source / "Brewfile").open("a") as tracked:
        _ = tracked.write("# local\n")
    local = commit(checkout.home, checkout.source, "Local work")
    result = checkout.update("--apply")
    assert result.returncode == 65
    assert result.stderr.strip() == "dotfiles: diverged"
    assert git(checkout.home, checkout.source, "rev-parse", "HEAD").stdout.strip() == local


@pytest.mark.parametrize("args", [["--force"], ["--apply", "--apply"]])
def test_invalid_arguments(checkout: Checkout, args: list[str]) -> None:
    result = checkout.update(*args)
    assert result.returncode == 64
    assert result.stderr.strip() == "dotfiles: invalid-arguments"
