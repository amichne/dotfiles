# HOME files move here one program at a time. Until then the layered
# installer keeps owning them.
{
  lib,
  pkgs,
  hostConfig,
  ...
}:
let
  # Keys are the former Homebrew names; values are nixpkgs attributes.
  inventory = lib.importJSON ./packages.json;
  select = set: map (name: pkgs.${name}) (builtins.attrValues set);
in
{
  # Set once for this configuration; read the Home Manager release notes before changing it.
  home.stateVersion = "27.05";

  home.packages =
    select inventory.core ++ lib.optionals hostConfig.development (select inventory.development);
}
