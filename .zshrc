# Interactive Zsh only. Use `zs` after changes to start a fresh shell.
[[ -o interactive ]] || return 0
[[ -z ${_SHELL_CONFIG_RESULT-} ]] || return "$_SHELL_CONFIG_RESULT"
typeset -g _SHELL_CONFIG_RESULT=0

typeset -U path fpath
_shell_source_root=${${(%):-%x}:A:h}
source "$_shell_source_root/.zprofile"
[[ $_shell_source_root == ${HOME:A} ]] || path=("$_shell_source_root/.local/bin" $path)

# Machine-specific additions and preferences, before tool activation.
if [[ -f ${ZDOTDIR:-$HOME}/.zshrc.local ]]; then
    source "${ZDOTDIR:-$HOME}/.zshrc.local" || { _SHELL_CONFIG_RESULT=$?; return "$_SHELL_CONFIG_RESULT"; }
fi

export EDITOR=${EDITOR:-nvim}
export VISUAL=${VISUAL:-$EDITOR}
export PAGER=${PAGER:-less}
# DiffNav's built-in Neon preset pairs with Ghostty's Neon Arcade palette.
export DIFFNAV_THEME=${DIFFNAV_THEME:-neon}
export LESS=${LESS:--FRiX}
HISTFILE=${ZDOTDIR:-$HOME}/.zsh_history
HISTSIZE=100000
SAVEHIST=100000
setopt APPEND_HISTORY EXTENDED_HISTORY SHARE_HISTORY HIST_IGNORE_SPACE
setopt HIST_EXPIRE_DUPS_FIRST HIST_IGNORE_DUPS HIST_FIND_NO_DUPS HIST_REDUCE_BLANKS
setopt AUTO_CD AUTO_PUSHD PUSHD_IGNORE_DUPS PUSHD_SILENT INTERACTIVE_COMMENTS
unsetopt BEEP FLOW_CONTROL
bindkey -e
# Ctrl-W deletes identifier/path parts; native ZLE retains kill-ring, undo,
# and numeric-argument behavior. Match plugin wrappers of this widget too.
autoload -Uz backward-kill-word-match
zle -N backward-kill-word backward-kill-word-match
zstyle ':zle:*backward-kill-word' word-style normal-subword
zstyle ':zle:*backward-kill-word' word-chars ''
bindkey '^W' backward-kill-word
bindkey '^[[H' beginning-of-line
bindkey '^[[F' end-of-line
bindkey '^[[3~' delete-char
bindkey '^[[1;5C' forward-word
bindkey '^[[1;5D' backward-word
bindkey '^[b' backward-word
bindkey '^[f' forward-word
# Up/Down search history by the prefix already typed; Ctrl-R belongs to Atuin.
autoload -Uz up-line-or-beginning-search down-line-or-beginning-search
zle -N up-line-or-beginning-search
zle -N down-line-or-beginning-search
bindkey '^[[A' up-line-or-beginning-search
bindkey '^[[B' down-line-or-beginning-search

# Package-manager completion directories must be present before compinit.
typeset -aU _shell_function_dirs
_shell_function_dirs=("${XDG_CONFIG_HOME:-$HOME/.config}/zsh/functions")
[[ $_shell_source_root == ${HOME:A} ]] || _shell_function_dirs+=("$_shell_source_root/.config/zsh/functions")
fpath=("${_shell_function_dirs[@]}" $fpath)
for _shell_functions in "${_shell_function_dirs[@]}"; do
    for _shell_function in "$_shell_functions"/*(.N); do
        [[ ${_shell_function:t} =~ '^[A-Za-z_][A-Za-z0-9_-]*$' ]] && autoload -Uz -- "${_shell_function:t}"
    done
done
unset _shell_source_root _shell_function_dirs _shell_functions _shell_function
# Explicitly generated completions take precedence; startup never regenerates them.
_shell_completion_dir="${XDG_CACHE_HOME:-$HOME/.cache}/austincomplete/zsh"
fpath=("$_shell_completion_dir" $fpath)
# Nix profiles first, highest priority first, then package-manager and system roots.
typeset -a _shell_shares
for _shell_share in ${=NIX_PROFILES-}; do
    _shell_shares=("$_shell_share/share" $_shell_shares)
done
_shell_shares+=(/opt/homebrew/share /usr/local/share /home/linuxbrew/.linuxbrew/share /usr/share)
for _shell_share in "${_shell_shares[@]}"; do
    for _shell_dir in "$_shell_share/zsh/site-functions" "$_shell_share/zsh-completions"; do
        [[ ! -d $_shell_dir ]] || fpath+=("$_shell_dir")
    done
done
autoload -Uz compinit
# Audit directories and rescan registrations so handler renames stay current.
compinit -i -D || _SHELL_CONFIG_RESULT=1
zmodload zsh/complist
zstyle ':completion:*' menu select
zstyle ':completion:*' matcher-list '' 'm:{a-zA-Z}={A-Za-z}'
zstyle ':completion:*' group-name ''
zstyle ':completion:*:descriptions' format '%F{yellow}%d%f'
zstyle ':completion:*' verbose yes
zstyle ':completion:*' squeeze-slashes true
zstyle ':completion:*' list-colors "${(s.:.)LS_COLORS}"

alias ls='eza --smart-group --group-directories-first --icons=auto'
alias l='eza --smart-group --group-directories-first --icons=auto --all'
alias zs='exec zsh -l'
# Remember the user's spelling before Zsh expands aliases and substitutions.
autoload -Uz add-zsh-hook
_ai_remember_line() { typeset -g _ai_command_line=$1; }
add-zsh-hook preexec _ai_remember_line
# In the devbox VM, report the directory with OSC 7 so that the Mac terminal
# opens new tabs and panes there. The VM mounts Mac directories at the same
# path, and the Mac terminal ignores a directory that does not exist there.
if [[ -n ${DEVBOX_VM-} ]]; then
    _devbox_report_directory() {
        local directory=${PWD//\%/%25}
        print -n -- "\e]7;file://localhost${directory// /%20}\a"
    }
    add-zsh-hook precmd _devbox_report_directory
fi
_ai_stage() { AI_ASK_LINE=${_ai_command_line-} command ai --terminal stage -- "$@"; }
_ai_argument() { AI_ASK_LINE=${_ai_command_line-} command ai --terminal argument </dev/null; }
# The global alias supplies a single argument. In command position only, the
# second alias replaces that same word with a filter that accepts stdin and argv.
_ai_word='"${${:-$(_ai_argument)}:?ai supplied no argument}"'
alias -g '$A'="$_ai_word"
alias "${_ai_word}=_ai_stage"
unset _ai_word
(( $+commands[nvim] )) && alias vim=nvim
alias root='rr'
_shell_keys() {
    zle -I
    command keys
    zle reset-prompt
}
zle -N _shell_keys
bindkey '^X?' _shell_keys

_shell_open_url() {
    if [[ $OSTYPE == darwin* ]]; then
        command open "$1"
    else
        command xdg-open "$1"
    fi
}

_shell_open_origin() {
    local remote url
    local -a match
    local http='^(https?://)([^/@]+@)?([^/]+)(/.+)$'
    local ssh='^ssh://([^/@]+@)?([^/:]+)(:[0-9]+)?/(.+)$'
    local scp='^([^/@:]+@)?([[:alnum:]._-]+):([^:].*)$'
    zle -I
    remote=$(command git remote get-url origin) || return
    if [[ $remote =~ $http ]]; then
        url="${match[1]}${match[3]}${match[4]}"
    elif [[ $remote =~ $ssh ]]; then
        url="https://${match[2]}/${match[4]}"
    elif [[ $remote != *://* && $remote =~ $scp ]]; then
        url="https://${match[2]}/${match[3]#/}"
    else
        zle -M 'The origin has no web address.'
        return 1
    fi
    url=${url%/}
    _shell_open_url "${url%.git}"
}

_shell_open_pr() {
    local url
    zle -I
    url=$(GH_PROMPT_DISABLED=1 command gh pr view --json state,url --jq 'select(.state == "OPEN").url') || return
    if [[ -z $url ]]; then
        zle -M 'No open pull request for this branch.'
        return 1
    fi
    _shell_open_url "$url"
}

zle -N _shell_open_origin
zle -N _shell_open_pr
bindkey '^G' _shell_open_origin
bindkey '^[[103;5u' _shell_open_origin
bindkey '^[[27;5;103~' _shell_open_origin
bindkey '^[[103;6u' _shell_open_pr
bindkey '^[[71;6u' _shell_open_pr
bindkey '^[[27;6;71~' _shell_open_pr
bindkey '^[[27;6;103~' _shell_open_pr
# Native prompt remains usable if an integration fails. Startup still returns
# failure and reports the failed stage; another missing tool cannot hide ZLE.
PROMPT='%F{cyan}%~%f %(?..%F{red}exit:%?%f)\n%# '
PROMPT=${PROMPT/\\n/$'\n'}
_shell_activate() {
    local init_code
    if (( ! $+commands[$1] )); then
        print -u2 -- "zsh: stage=$1 outcome=missing-command; run darwin-rebuild switch"
        _SHELL_CONFIG_RESULT=127
        return
    fi
    if init_code=$("$@"); then
        if ! eval "$init_code"; then
            print -u2 -- "zsh: stage=$1 outcome=activation-failed"
            _SHELL_CONFIG_RESULT=1
        fi
    else
        print -u2 -- "zsh: stage=$1 outcome=init-failed"
        _SHELL_CONFIG_RESULT=1
    fi
}
MISE_OFFLINE=1 _shell_activate mise activate zsh
if (( $+commands[mise] )) && [[ ! -f $_shell_completion_dir/_mise ]]; then
    MISE_OFFLINE=1 _shell_activate mise completion zsh
fi
if [[ ! -f $_shell_completion_dir/_atuin ]]; then
    _shell_activate atuin gen-completions --shell zsh
fi
unset _shell_completion_dir
_shell_activate zoxide init zsh
_shell_activate wt config shell init zsh
# fzf provides Ctrl-T files, Alt-C directories, and **<Tab> fuzzy completion.
export FZF_DEFAULT_OPTS=${FZF_DEFAULT_OPTS:---height=40% --layout=reverse --border=rounded}
export FZF_DEFAULT_COMMAND='fd --type f --hidden --exclude .git --exclude .dotfiles.git'
export FZF_CTRL_T_COMMAND=$FZF_DEFAULT_COMMAND
export FZF_ALT_C_COMMAND='fd --type d --hidden --exclude .git --exclude .dotfiles.git'
# fzf parses this string again; preserve quotes around the preview command.
export FZF_CTRL_T_OPTS=${FZF_CTRL_T_OPTS:-"--preview 'bat --color=always --style=numbers --line-range=:200 -- {}' --preview-window=right:50%"}
if [[ -o zle && -t 0 && -t 1 ]]; then
    FZF_CTRL_R_COMMAND='' _shell_activate fzf --zsh
fi
_shell_activate atuin init zsh --disable-up-arrow
export STARSHIP_CONFIG=${STARSHIP_CONFIG:-${XDG_CONFIG_HOME:-$HOME/.config}/starship.toml}
_shell_activate starship init zsh
unfunction _shell_activate

# Small system packages; no framework or plugin manager at shell startup.
# Syntax highlighting must be loaded after completion and every ZLE integration.
ZSH_AUTOSUGGEST_STRATEGY=(history)
ZSH_AUTOSUGGEST_HIGHLIGHT_STYLE='fg=8'
for _shell_plugin in zsh-autosuggestions zsh-syntax-highlighting; do
    _shell_plugin_file=''
    for _shell_share in ${ZSH_PLUGIN_ROOT:+"$ZSH_PLUGIN_ROOT"} "${_shell_shares[@]}"; do
        if [[ -r $_shell_share/$_shell_plugin/$_shell_plugin.zsh ]]; then
            _shell_plugin_file=$_shell_share/$_shell_plugin/$_shell_plugin.zsh
            break
        fi
    done
    if [[ -n $_shell_plugin_file ]]; then
        if ! source "$_shell_plugin_file"; then
            print -u2 -- "zsh: stage=$_shell_plugin outcome=source-failed"
            _SHELL_CONFIG_RESULT=1
        elif [[ $_shell_plugin == zsh-autosuggestions ]]; then
            # Word-match widgets pass literal text to this native widget.
            # Autosuggestions' builtin wrapper drops those arguments.
            ZSH_AUTOSUGGEST_IGNORE_WIDGETS+=(copy-region-as-kill)
        fi
    else
        print -u2 -- "zsh: stage=$_shell_plugin outcome=missing-plugin; install the $_shell_plugin system package"
        _SHELL_CONFIG_RESULT=127
    fi
done
unset _shell_share _shell_shares _shell_dir _shell_plugin _shell_plugin_file
(( _SHELL_CONFIG_RESULT != 0 )) || typeset -g _SHELL_CONFIG_LOADED=1
return "$_SHELL_CONFIG_RESULT"
