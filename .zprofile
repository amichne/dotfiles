# Shared by login and interactive shells. Package managers take precedence over
# old local links and mise shims: Nix profiles first, then Homebrew for what
# Nix does not provide.
typeset -U path
typeset -a _shell_managed
# NIX_PROFILES lists profiles from lowest to highest priority.
for _shell_profile in ${=NIX_PROFILES-}; do
    [[ ! -d $_shell_profile/bin ]] || _shell_managed=("$_shell_profile/bin" $_shell_managed)
done
for _shell_brew in ${HOMEBREW_PREFIX:+"$HOMEBREW_PREFIX"} /opt/homebrew /home/linuxbrew/.linuxbrew /usr/local; do
    if [[ -x $_shell_brew/bin/brew ]]; then
        _shell_managed+=("$_shell_brew/bin")
        break
    fi
done
path=($_shell_managed "$HOME/.local/bin" "${MISE_DATA_DIR:-${XDG_DATA_HOME:-$HOME/.local/share}/mise}/shims" $path)
unset _shell_brew _shell_profile _shell_managed

# Machine-specific path additions; they take precedence over the entries above.
[[ ! -r ${ZDOTDIR:-$HOME}/.zprofile.local ]] || source "${ZDOTDIR:-$HOME}/.zprofile.local"
