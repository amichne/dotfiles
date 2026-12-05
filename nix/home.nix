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

  # nixpkgs attribute paths such as "python3Packages.grip"; an unknown path fails evaluation.
  inventory = lib.importJSON ./packages.json;
  select = map (name: lib.getAttrFromPath (lib.splitString "." name) pkgs);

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

  home.packages =
    select inventory.core ++ lib.optionals hostConfig.development (select inventory.development);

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
}
