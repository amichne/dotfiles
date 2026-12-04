{
  lib,
  pkgs,
  inputs,
  hostConfig,
  ...
}:
let
  brew = lib.importJSON ./homebrew.json;
in
{
  nixpkgs.hostPlatform = hostConfig.platform;
  # Allow each unfree package by name; any other unfree package fails evaluation.
  nixpkgs.config.allowUnfreePredicate =
    package:
    builtins.elem (lib.getName package) [
      "acli"
    ];

  # The Determinate installer owns the Nix daemon and /etc/nix/nix.conf.
  nix.enable = false;

  system.primaryUser = hostConfig.user;
  # Set once for this configuration; read `darwin-rebuild changelog` before changing it.
  system.stateVersion = 7;

  users.users.${hostConfig.user}.home = hostConfig.home;

  # nix-darwin writes /etc/zshenv so every Zsh sees the Nix profiles. The
  # personal .zshrc owns completion and the prompt, so the system files skip them.
  programs.zsh = {
    enable = true;
    enableCompletion = false;
    enableBashCompletion = false;
    promptInit = "";
  };
  environment.shells = [ pkgs.zsh ];
  # Link package completions into the per-user profile for fpath.
  environment.pathsToLink = [ "/share/zsh" ];
  # The pinned JDK for Gradle and Kotlin; a project's mise.toml can still override it.
  environment.variables.JAVA_HOME = "${pkgs.temurin-bin-25.home}";
  # .zshrc reads both plugins from this root before any other location.
  environment.variables.ZSH_PLUGIN_ROOT = "${pkgs.linkFarm "zsh-plugins" [
    {
      name = "zsh-autosuggestions";
      path = "${pkgs.zsh-autosuggestions}/share/zsh-autosuggestions";
    }
    {
      name = "zsh-syntax-highlighting";
      path = "${pkgs.zsh-syntax-highlighting}/share/zsh-syntax-highlighting";
    }
  ]}";

  # Homebrew installs what nixpkgs does not provide or what must stay on
  # Homebrew: GUI casks, services with data, libraries, and tools whose Nix
  # build would shadow a system command. Activation uninstalls every
  # undeclared formula, cask, and tap, so Homebrew matches this list.
  homebrew = {
    enable = true;
    onActivation = {
      autoUpdate = false;
      upgrade = false;
      cleanup = "uninstall";
    };
    taps = brew.taps;
    brews = brew.core.brews ++ lib.optionals hostConfig.development brew.development.brews;
    casks = brew.core.casks ++ lib.optionals hostConfig.development brew.development.casks;
  };

  home-manager = {
    useGlobalPkgs = true;
    useUserPackages = true;
    # Home Manager moves an unmanaged file aside instead of failing activation.
    backupFileExtension = "before-nix";
    extraSpecialArgs = { inherit inputs hostConfig; };
    users.${hostConfig.user} = import ./home.nix;
  };
}
