#!/usr/bin/env bash
# Runs inside the devbox VM: installs Nix once, then builds and activates the
# Linux Home Manager configuration from a flake. The `devbox` Zsh function
# pipes this script into the VM; it never runs on the Mac.
#
# Usage: bash devbox-provision.sh <flake>
set -euo pipefail

[ "$#" -eq 1 ] || {
    echo "MISSING_ARGUMENT: pass the flake reference, such as github:amichne/dotfiles" >&2
    exit 2
}
flake=$1

# A total mapping from the VM architecture to a Nix platform.
architecture=$(uname -m)
case "$architecture" in
    aarch64) platform=aarch64-linux ;;
    x86_64) platform=x86_64-linux ;;
    *)
        echo "UNSUPPORTED_ARCHITECTURE: $architecture has no Linux platform in the flake" >&2
        exit 2
        ;;
esac

user=${USER:?MISSING_ENV: USER is not set in the VM session}
home=${HOME:?MISSING_ENV: HOME is not set in the VM session}
# The host file is Nix source; reject characters that would end a Nix string.
for value in "$user" "$home"; do
    case "$value" in
        *'"'* | *'\'* | *'$'*)
            echo "INVALID_HOST_VALUE: $value contains a quote, backslash, or dollar sign" >&2
            exit 2
            ;;
    esac
done

nix_profile=/nix/var/nix/profiles/default/etc/profile.d/nix-daemon.sh
if [ ! -r "$nix_profile" ]; then
    echo "devbox-provision: installing Nix with the Determinate installer" >&2
    curl --proto '=https' --tlsv1.2 -sSf -L https://install.determinate.systems/nix |
        sh -s -- install --no-confirm
fi
[ -r "$nix_profile" ] || {
    echo "MISSING_NIX: $nix_profile does not exist after installation" >&2
    exit 1
}
# The profile script reads unset variables.
set +u
# shellcheck source=/dev/null
. "$nix_profile"
set -u

# The machine identity stays in the VM, outside the public inventory.
host=${XDG_CONFIG_HOME:-$home/.config}/dotfiles-host
mkdir -p "$host"
cat > "$host/default.nix" << EOF
# Written by devbox-provision.sh for this VM.
{
  user = "$user";
  home = "$home";
  platform = "$platform";
  development = true;
}
EOF

echo "devbox-provision: building the Home Manager configuration from $flake" >&2
generation=$(
    nix build --no-link --print-out-paths --no-write-lock-file \
        --override-input linuxHost "path:$host" \
        "$flake#homeConfigurations.default.activationPackage"
)
# Home Manager moves an unmanaged file aside instead of failing activation.
HOME_MANAGER_BACKUP_EXT=before-nix "$generation/activate"
