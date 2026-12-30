#!/bin/sh
# Install the personal Slopsentral plugins in a Claude Code or Codex cloud environment.
# For Claude Code, also install the pull request and commit rule with its templates,
# and merge the shared settings into ~/.claude/settings.json.
# Name each host to set up. Put the same lines in the environment's setup script:
#   f=$(mktemp) && curl -fsSL https://raw.githubusercontent.com/amichne/dotfiles/main/scripts/cloud-agents.sh -o "$f" && sh "$f" claude
# Use codex in place of claude for a Codex environment, or name both.
# Slopsentral's cloud-setup.sh installs the plugins. A failed install step is
# reported and does not stop the session; set CLOUD_AGENTS_STRICT=1 to exit 1.
set -u

plugins='kotlin-engineering software-engineering repository-knowledge developer-tooling'
dotfiles=https://raw.githubusercontent.com/amichne/dotfiles/main
pull_requests='feature fix performance refactor'
installer=https://raw.githubusercontent.com/amichne/slopsentral/main/cloud-setup.sh
strict=${CLOUD_AGENTS_STRICT:-0}

fail() {
    code=$1
    shift
    printf 'cloud-agents: %s\n' "$*" >&2
    exit "$code"
}

[ "$#" -gt 0 ] || fail 64 'MISSING_ARGUMENT: name each host to set up: claude, codex'
for host in "$@"; do
    case $host in
        claude | codex) ;;
        *) fail 64 "UNSUPPORTED_HOST: '$host'; use claude or codex" ;;
    esac
done
case $strict in
    0 | 1) ;;
    *) fail 64 "INVALID_ENV: CLOUD_AGENTS_STRICT is '$strict'; use 0 or 1" ;;
esac
for tool in curl bash; do
    command -v "$tool" > /dev/null 2>&1 || fail 69 "MISSING_TOOL: $tool is not on PATH"
done

# Install one tracked file at the same path under HOME. A failed download leaves
# an existing file in place.
fetch_home_file() {
    target=$HOME/$1
    staged=$(mktemp) || fail 73 'TEMP_FAILED: mktemp could not create a file'
    if curl --proto '=https' --tlsv1.2 --fail --silent --show-error --location \
        --retry 2 --max-time 30 "$dotfiles/$1" --output "$staged" &&
        mkdir -p "$(dirname "$target")" && chmod 644 "$staged" && mv -f "$staged" "$target"; then
        return 0
    fi
    rm -f -- "$staged"
    printf 'cloud-agents: HOME_FILE_FAILED: %s\n' "$1" >&2
    return 1
}

# Replace the top-level keys that the shared settings hold, as scripts/home.py does,
# and keep every other key. The rename is last, so a failed step leaves the settings as they were.
merge_settings() {
    target=$HOME/.claude/settings.json
    mkdir -p "$HOME/.claude" || fail 73 "TEMP_FAILED: mkdir could not create $HOME/.claude"
    work=$(mktemp -d "$HOME/.claude/.settings.XXXXXX") ||
        fail 73 "TEMP_FAILED: mktemp could not create a directory in $HOME/.claude"
    if curl --proto '=https' --tlsv1.2 --fail --silent --show-error --location \
        --retry 2 --max-time 30 "$dotfiles/.config/claude/settings.json" --output "$work/shared" &&
        if [ -e "$target" ]; then cp -p "$target" "$work/live"; else printf '{}\n' > "$work/live"; fi &&
        cp -p "$work/live" "$work/merged" &&
        jq -es 'if length == 2 and all(type == "object") then .[0] + .[1] else error("not two objects") end' \
            "$work/live" "$work/shared" > "$work/merged" &&
        mv -f "$work/merged" "$target"; then
        rm -rf -- "$work"
        return 0
    fi
    rm -rf -- "$work"
    printf 'cloud-agents: SETTINGS_FAILED: %s\n' "$target" >&2
    return 1
}

for host in "$@"; do
    [ "$host" = claude ] || continue
    [ -n "${HOME:-}" ] || fail 78 'MISSING_ENV: HOME is not set'
    missing=0
    for name in $pull_requests; do
        fetch_home_file ".config/pull-requests/$name.md" || missing=1
    done
    fetch_home_file .claude/rules/pull-requests-and-commits.md || missing=1
    merge_settings || missing=1
    [ "$missing" = 0 ] || [ "$strict" = 0 ] || exit 1
done

script=$(mktemp) || fail 73 'TEMP_FAILED: mktemp could not create a file'
trap 'rm -f -- "$script"' EXIT
if ! curl --proto '=https' --tlsv1.2 --fail --silent --show-error --location \
    --retry 2 --max-time 120 "$installer" --output "$script"; then
    printf 'cloud-agents: DOWNLOAD_FAILED: %s\n' "$installer" >&2
    [ "$strict" = 0 ] || exit 1
    exit 0
fi

SLOPSENTRAL_HOSTS="$*" SLOPSENTRAL_PLUGINS=$plugins SLOPSENTRAL_CLOUD_STRICT=$strict bash "$script"
