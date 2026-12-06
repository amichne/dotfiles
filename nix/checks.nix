# Assertions about a built fixture HOME. Each failure names what is missing.
# `home` is the Home Manager configuration; `environment` holds the variables
# that the system (macOS) or Home Manager (Linux) exports to every Zsh.
{
  pkgs,
  home,
  environment,
}:
let
  inherit (pkgs) lib;
  plugins = environment.ZSH_PLUGIN_ROOT;
  commands = import ./commands.nix;
  javaHome = environment.JAVA_HOME;
  linux = pkgs.stdenv.hostPlatform.isLinux;
in
pkgs.runCommand "dotfiles-layout-check" { } ''
  fail() { echo "LAYOUT_CHECK: $*" >&2; exit 1; }
  for command in ${lib.escapeShellArgs commands}; do
    [ -x "${home.home.path}/bin/$command" ] || fail "missing command $command in the Home Manager profile"
  done
  for plugin in zsh-autosuggestions zsh-syntax-highlighting; do
    [ -r "${plugins}/$plugin/$plugin.zsh" ] || fail "missing plugin $plugin under ZSH_PLUGIN_ROOT"
  done
  [ -d "${home.home.path}/share/zsh/site-functions" ] || fail "missing share/zsh/site-functions in the Home Manager profile"
  [ -x "${javaHome}/bin/java" ] || fail "JAVA_HOME has no bin/java"

  # Each linked entry resolves into one source tree that also holds its siblings.
  files=${home.home-files}
  resolve() { ${pkgs.coreutils}/bin/readlink -f "$files/$1"; }
  root=$(dirname "$(resolve .zshrc)")
  for name in .zshenv .zprofile .zshrc .local/bin/dotfiles; do
    [ "$(resolve "$name")" = "$root/$name" ] || fail "$name does not resolve into $root"
  done
  [ -d "$root/.config/zsh/functions" ] || fail "missing .config/zsh/functions beside .zshrc"
  nvim_root=$(dirname "$(resolve .config/nvim/init.lua)")
  [ -r "$nvim_root/lua/editor/options.lua" ] || fail "missing Neovim modules beside init.lua"
  grep -q "path = \"$root/.config/git/config\"" "$files/.config/git/config" ||
    fail "Git config does not include the source aliases"
  # Nix owns global tools; a [tools] table here would shadow them with mise installs.
  [ "$(resolve .config/mise/config.toml)" = "$root/.config/mise/config.toml" ] ||
    fail "mise config does not resolve into $root"
  ! grep -q '^\[tools\]' "$files/.config/mise/config.toml" ||
    fail "global mise config declares tools that Nix installs"

  ${lib.optionalString linux ''
    # Linux has no system module: Home Manager writes the Zsh environment and the
    # devbox entry script.
    environment_file="$files/.config/zsh/environment.zsh"
    [ -r "$environment_file" ] || fail "missing .config/zsh/environment.zsh"
    for name in NIX_PROFILES JAVA_HOME ZSH_PLUGIN_ROOT; do
      grep -q "^export $name=" "$environment_file" || fail "environment.zsh does not export $name"
    done
    grep -q "^export NIX_PROFILES=.*${home.home.profileDirectory}" "$environment_file" ||
      fail "NIX_PROFILES does not name the Home Manager profile"
    [ -x "$files/.local/bin/devbox-login" ] || fail "missing .local/bin/devbox-login"
  ''}

  # Start an interactive Zsh from the built HOME with only the built profile on PATH.
  # -d skips the builder's /etc rc files, which can reset NIX_PROFILES. On a
  # switched system, /etc/zshenv (macOS) or environment.zsh (Linux) sets these
  # variables; the copy drops environment.zsh because it names the real profile.
  export HOME=$TMPDIR/home XDG_CONFIG_HOME=$TMPDIR/home/.config
  mkdir -p "$HOME"
  cp -R "$files/." "$HOME/"
  chmod -R u+w "$HOME"
  rm -f "$HOME/.config/zsh/environment.zsh"
  export ZDOTDIR=$HOME NIX_PROFILES="${home.home.path}" ZSH_PLUGIN_ROOT="${plugins}"
  export PATH=${pkgs.coreutils}/bin:/usr/bin:/bin TERM=dumb
  ${pkgs.zsh}/bin/zsh -d -i -c 'print -r -- "result=$_SHELL_CONFIG_RESULT"' > result 2> errors || true
  ${pkgs.gnugrep}/bin/grep -qx 'result=0' result || { cat errors >&2; fail "interactive Zsh startup reported a failure"; }
  touch "$out"
''
