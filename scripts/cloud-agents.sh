#!/bin/sh
# Install the personal Slopsentral plugins in a Claude Code or Codex cloud environment.
# Name each host to set up. Put the same lines in the environment's setup script:
#   f=$(mktemp) && curl -fsSL https://raw.githubusercontent.com/amichne/dotfiles/main/scripts/cloud-agents.sh -o "$f" && sh "$f" claude
# Use codex in place of claude for a Codex environment, or name both.
# Slopsentral's cloud-setup.sh installs the plugins. A failed install step is
# reported and does not stop the session; set CLOUD_AGENTS_STRICT=1 to exit 1.
set -u

plugins='kotlin-engineering software-engineering repository-knowledge developer-tooling'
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

script=$(mktemp) || fail 73 'TEMP_FAILED: mktemp could not create a file'
trap 'rm -f -- "$script"' EXIT
if ! curl --proto '=https' --tlsv1.2 --fail --silent --show-error --location \
    --retry 2 --max-time 120 "$installer" --output "$script"; then
    printf 'cloud-agents: DOWNLOAD_FAILED: %s\n' "$installer" >&2
    [ "$strict" = 0 ] || exit 1
    exit 0
fi

SLOPSENTRAL_HOSTS="$*" SLOPSENTRAL_PLUGINS=$plugins SLOPSENTRAL_CLOUD_STRICT=$strict bash "$script"
