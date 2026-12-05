# The nixpkgs configuration shared by the system and the development shells.
{ lib }:
{
  # Allow each unfree package by name; any other unfree package fails evaluation.
  allowUnfreePredicate =
    package:
    builtins.elem (lib.getName package) [
      "acli"
      # On Linux, acli wraps this package.
      "acli-unwrapped"
    ];
}
