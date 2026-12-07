#!/bin/sh
# Install the command-line tools with mise and link HOME to this checkout.
# Needs no root and no package manager. Rerun it after pulling a change.
set -eu

root=$(CDPATH='' cd -- "$(dirname -- "$0")/.." && pwd -P)
fail() {
    code=$1
    shift
    printf 'bootstrap: %s\n' "$*" >&2
    exit "$code"
}
case ${HOME:-} in
    /*) ;;
    *) fail 78 'MISSING_ENV: set HOME to your home directory' ;;
esac
command -v git > /dev/null 2>&1 || fail 69 'MISSING_TOOL: git is not on PATH; on macOS run xcode-select --install'

# The mise release the installer fetches when mise is absent; the installer
# checks the archive against the release's SHASUMS256.txt.
mise_version=v2026.12.3
mise=${MISE_INSTALL_PATH:-$HOME/.local/bin/mise}

if [ ! -x "$mise" ]; then
    command -v curl > /dev/null 2>&1 || fail 69 'MISSING_TOOL: curl is not on PATH'
    installer=$(mktemp)
    trap 'rm -f -- "$installer"' EXIT
    printf '==> mise %s into %s\n' "$mise_version" "$mise"
    curl --proto '=https' --tlsv1.2 --fail --silent --show-error --location \
        https://mise.run --output "$installer"
    MISE_VERSION=$mise_version MISE_INSTALL_PATH=$mise MISE_INSTALL_HELP=0 sh "$installer"
fi

# Use the checkout's tool list and lock, as .zshenv does for every shell, and
# find mise where .zprofile does.
export MISE_GLOBAL_CONFIG_FILE="$root/.config/mise/config.toml"
PATH="$(dirname -- "$mise"):$PATH"
export PATH
printf '==> tools from %s\n' "$MISE_GLOBAL_CONFIG_FILE"
"$mise" install --locked

home() {
    "$mise" exec -- uv run --locked --script "$root/scripts/home.py" "$@"
}
printf '==> HOME links\n'
home link
printf '==> Zsh plugins\n'
home plugins
printf '==> check\n'
home check
printf 'bootstrap: done; open a new shell\n'
