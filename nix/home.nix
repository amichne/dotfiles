# Home Manager owns the HOME entries this repository provides. Each one links
# into the flake's store copy of the checkout, so the startup files and
# editor resolve their siblings in the same pinned source.
{
  lib,
  pkgs,
  inputs,
  hostConfig,
  ...
}:
let
  source = inputs.self;
  from = path: "${source}/${path}";

  packages = import ./packages.nix { inherit pkgs; };

  # Pi writes its own state beside these files, so each public file is linked
  # on its own instead of the whole directory.
  # List names from a path literal: an attribute name cannot refer to a store path.
  piRoot = "${source}/.pi/agent";
  piFiles = map (path: lib.removePrefix "${toString ../.pi/agent}/" (toString path)) (
    lib.filesystem.listFilesRecursive ../.pi/agent
  );
in
{
  # Set once for this configuration; read the Home Manager release notes before changing it.
  home.stateVersion = "27.05";

  home.packages = packages.core ++ lib.optionals hostConfig.development packages.development;

  home.file = {
    # Personal additions belong in ~/.zshenv.local, ~/.zprofile.local, and ~/.zshrc.local.
    ".zshenv".source = from ".zshenv";
    ".zprofile".source = from ".zprofile";
    ".zshrc".source = from ".zshrc";
    ".local/bin/dotfiles".source = from ".local/bin/dotfiles";
    ".gradle/init.d/cache-retention.init.gradle.kts".source =
      from ".gradle/init.d/cache-retention.init.gradle.kts";
  }
  // lib.listToAttrs (
    map (path: {
      name = ".pi/agent/${path}";
      value.source = "${piRoot}/${path}";
    }) piFiles
  );

  xdg.configFile = {
    # Identity and other private Git settings stay in ~/.gitconfig.
    "git/config".text = ''
      [include]
      	path = "${from ".config/git/config"}"
    '';
    "starship.toml".source = from ".config/starship.toml";
    "mise/config.toml".source = from ".config/mise/config.toml";
    "nvim/init.lua".source = from ".config/nvim/init.lua";
    "ghostty/themes/Neon Arcade".source = from ".config/ghostty/themes/Neon Arcade";
    # Machine-specific Ghostty settings go in config.local beside this file.
    "ghostty/config.ghostty".text = ''
      theme = Neon Arcade
      custom-shader = ${from ".config/ghostty/cursor-trail.glsl"}
      config-file = ?${hostConfig.home}/.config/ghostty/config.local
    '';
  };

  # A project's .envrc loads its own environment, such as `use flake`, on cd.
  # nix-direnv caches each flake shell and keeps it from garbage collection.
  # .zshrc installs the hook, because Home Manager does not manage Zsh here.
  programs.direnv = {
    enable = true;
    nix-direnv.enable = true;
    enableZshIntegration = false;
    config.global.hide_env_diff = true;
  };
}
