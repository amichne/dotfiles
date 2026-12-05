# Select the nixpkgs attributes that packages.json names for the host platform.
# Attribute paths such as "python3Packages.grip"; an unknown path fails evaluation.
{ pkgs }:
let
  inherit (pkgs) lib;
  inventory = lib.importJSON ./packages.json;
  select = map (name: lib.getAttrFromPath (lib.splitString "." name) pkgs);
in
{
  core = select inventory.core;
  # macosDevelopment holds tools that nixpkgs builds only for macOS.
  development =
    select inventory.development
    ++ lib.optionals pkgs.stdenv.hostPlatform.isDarwin (select inventory.macosDevelopment);
}
