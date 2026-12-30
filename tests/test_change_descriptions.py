from __future__ import annotations

import json
import os
import re
import stat
import subprocess
from pathlib import Path

import pytest

from .conftest import ROOT, Home

RULE = ".claude/rules/pull-requests-and-commits.md"
TEMPLATES = sorted(
    str(path.relative_to(ROOT)) for path in (ROOT / ".config/pull-requests").glob("*.md")
)
HOME_FILES = [*TEMPLATES, RULE]


@pytest.fixture
def linked(home: Home, tmp_path: Path) -> Home:
    # A HOME whose Git reads only the tracked configuration.
    path = tmp_path / "linked home"
    (path / ".config/git").mkdir(parents=True)
    (path / ".config/git/config").symlink_to(ROOT / ".config/git/config")
    env = {
        **home.env,
        "HOME": str(path),
        "XDG_CONFIG_HOME": str(path / ".config"),
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_AUTHOR_NAME": "Test",
        "GIT_AUTHOR_EMAIL": "test@example.com",
        "GIT_COMMITTER_NAME": "Test",
        "GIT_COMMITTER_EMAIL": "test@example.com",
    }
    _ = env.pop("GIT_CONFIG_GLOBAL", None)
    return Home(path, home.tools, env)


def commit(home: Home, editor: str) -> subprocess.CompletedProcess[str]:
    script = home.path / "editor"
    _ = script.write_text(f"#!/bin/sh\n{editor}\n", encoding="utf-8")
    script.chmod(0o755)
    home.env["GIT_EDITOR"] = f"'{script}'"
    assert home.run("git", "init", "--quiet").returncode == 0
    return home.run("git", "commit", "--allow-empty", "--quiet")


WRITE_SUBJECT = 'cp "$1" "$HOME/seen"; printf "area: subject\\n" | cat - "$HOME/seen" > "$1"'


def test_commit_works_before_the_template_is_linked(linked: Home) -> None:
    result = commit(linked, WRITE_SUBJECT)
    assert result.returncode == 0, result.stderr


def test_commit_template_prompts_never_reach_the_message(linked: Home) -> None:
    for name in ("message", "message.config"):
        (linked.path / ".config/git" / name).symlink_to(ROOT / ".config/git" / name)
    result = commit(linked, WRITE_SUBJECT)
    assert result.returncode == 0, result.stderr
    assert "# area: what is different now" in (linked.path / "seen").read_text()
    assert linked.run("git", "log", "-1", "--format=%B").stdout.strip() == "area: subject"


def test_unedited_commit_template_makes_no_commit(linked: Home) -> None:
    for name in ("message", "message.config"):
        (linked.path / ".config/git" / name).symlink_to(ROOT / ".config/git" / name)
    assert commit(linked, "true").returncode != 0


def test_rule_names_each_template() -> None:
    named = set(re.findall(r"^\| `(\w+\.md)` \|", (ROOT / RULE).read_text(), re.MULTILINE))
    assert named == {Path(name).name for name in TEMPLATES}


def cloud_setup(home: Home, curl: str) -> subprocess.CompletedProcess[str]:
    # The stub serves the checkout, and an installer that does nothing.
    stub = home.tools / "curl"
    _ = stub.write_text(curl, encoding="utf-8")
    stub.chmod(0o755)
    home.env["CHECKOUT"] = str(ROOT)
    return home.run("sh", str(ROOT / "scripts/cloud-agents.sh"), "claude")


SERVE = """#!/bin/sh
while [ "$#" -gt 0 ]; do
    case $1 in
        --output) output=$2; shift ;;
        https://*) url=$1 ;;
    esac
    shift
done
case $url in
    */amichne/dotfiles/main/*) cp "$CHECKOUT/${url#*/dotfiles/main/}" "$output" ;;
    *) printf 'exit 0\\n' > "$output" ;;
esac
"""


def test_cloud_setup_installs_the_rule_and_each_template(home: Home) -> None:
    result = cloud_setup(home, SERVE)
    assert result.returncode == 0, result.stderr
    for name in HOME_FILES:
        installed = home.path / name
        assert installed.read_bytes() == (ROOT / name).read_bytes(), name
        assert stat.S_IMODE(os.stat(installed).st_mode) == 0o644


def test_cloud_setup_merges_the_shared_settings_and_keeps_other_keys(home: Home) -> None:
    settings = home.path / ".claude/settings.json"
    settings.parent.mkdir(parents=True, exist_ok=True)
    live = {"model": "kept", "permissions": "replaced"}
    _ = settings.write_text(json.dumps(live), encoding="utf-8")
    result = cloud_setup(home, SERVE)
    assert result.returncode == 0, result.stderr
    shared = json.loads((ROOT / ".config/claude/settings.json").read_bytes())
    assert json.loads(settings.read_bytes()) == {**live, **shared}


def test_cloud_setup_leaves_settings_that_it_cannot_parse(home: Home) -> None:
    settings = home.path / ".claude/settings.json"
    settings.parent.mkdir(parents=True, exist_ok=True)
    _ = settings.write_text("{", encoding="utf-8")
    result = cloud_setup(home, SERVE)
    assert "SETTINGS_FAILED" in result.stderr
    assert settings.read_text(encoding="utf-8") == "{"


def test_cloud_setup_reports_a_failed_download_and_honors_strict(home: Home) -> None:
    offline = "#!/bin/sh\nexit 22\n"
    lenient = cloud_setup(home, offline)
    assert lenient.returncode == 0
    assert f"HOME_FILE_FAILED: {RULE}" in lenient.stderr
    assert not (home.path / RULE).exists()
    home.env["CLOUD_AGENTS_STRICT"] = "1"
    assert cloud_setup(home, offline).returncode == 1
