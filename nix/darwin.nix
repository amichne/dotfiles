{ lib, hostConfig, ... }:
let
  inventory = lib.importJSON ./homebrew.json;
  sets = [ inventory.core ] ++ lib.optional hostConfig.development inventory.development;
in
{
  nixpkgs.hostPlatform = hostConfig.platform;

  # The Determinate installer owns the Nix daemon and /etc/nix/nix.conf.
  nix.enable = false;

  system.primaryUser = hostConfig.user;
  # Set once for this configuration; read `darwin-rebuild changelog` before changing it.
  system.stateVersion = 7;

  users.users.${hostConfig.user}.home = hostConfig.home;

  # Step 1 keeps Homebrew as the installer and moves its inventory here.
  # Cleanup stays off until every installed package is declared.
  homebrew = {
    enable = true;
    onActivation = {
      autoUpdate = false;
      upgrade = false;
      cleanup = "none";
    };
    taps = inventory.taps;
    brews = lib.concatMap (set: set.brews) sets;
    casks = lib.concatMap (set: set.casks) sets;
  };

  home-manager = {
    useGlobalPkgs = true;
    useUserPackages = true;
    # Home Manager moves an unmanaged file aside instead of failing activation.
    backupFileExtension = "before-nix";
    users.${hostConfig.user} = import ./home.nix;
  };
}
