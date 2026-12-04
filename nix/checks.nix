# Assertions about the built fixture system. Each failure names what is missing.
{ pkgs, system }:
let
  config = system.config;
  home = config.home-manager.users.${config.system.primaryUser};
  plugins = config.environment.variables.ZSH_PLUGIN_ROOT;
  commands = [
    "uv"
    "mise"
    "git"
    "gh"
    "wt"
    "nvim"
    "shellcheck"
    "zsh"
    "atuin"
    "zoxide"
    "starship"
    "node"
    "rg"
    "fd"
    "fzf"
    "gum"
    "bat"
    "eza"
    "yazi"
    "diffnav"
    "delta"
    "ty"
    "ruff"
    "biome"
    "codex-acp"
    "jq"
    "acli"
  ];
in
pkgs.runCommand "dotfiles-layout-check" { } ''
  fail() { echo "LAYOUT_CHECK: $*" >&2; exit 1; }
  for command in ${pkgs.lib.escapeShellArgs commands}; do
    [ -x "${home.home.path}/bin/$command" ] || fail "missing command $command in the Home Manager profile"
  done
  for plugin in zsh-autosuggestions zsh-syntax-highlighting; do
    [ -r "${plugins}/$plugin/$plugin.zsh" ] || fail "missing plugin $plugin under ZSH_PLUGIN_ROOT"
  done
  [ -d "${home.home.path}/share/zsh/site-functions" ] || fail "missing share/zsh/site-functions in the Home Manager profile"
  touch "$out"
''
