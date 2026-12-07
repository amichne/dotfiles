# Shared by login and interactive shells. mise owns the command-line tools;
# ~/.local/bin holds mise itself; Homebrew, where present, supplies only what
# mise cannot install.
typeset -U path
typeset -a _shell_brew_bin
for _shell_brew in ${HOMEBREW_PREFIX:+"$HOMEBREW_PREFIX"} /opt/homebrew /home/linuxbrew/.linuxbrew /usr/local; do
    if [[ -x $_shell_brew/bin/brew ]]; then
        _shell_brew_bin=("$_shell_brew/bin")
        break
    fi
done
path=("${MISE_DATA_DIR:-${XDG_DATA_HOME:-$HOME/.local/share}/mise}/shims" "$HOME/.local/bin" $_shell_brew_bin $path)
unset _shell_brew _shell_brew_bin

# Machine-specific path additions; they take precedence over the entries above.
[[ ! -r ${ZDOTDIR:-$HOME}/.zprofile.local ]] || source "${ZDOTDIR:-$HOME}/.zprofile.local"
