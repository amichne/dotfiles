# Parse a raw host attribute set into the one shape the modules consume.
# `os` names the system the output builds: "darwin" for nix-darwin, "linux"
# for standalone Home Manager. Each failure names the field and how to supply it.
{ lib }:
os: raw:
let
  fail = code: message: throw "${code}: ${message}";

  known = [
    "user"
    "home"
    "platform"
    "development"
  ];

  unknown = lib.subtractLists known (builtins.attrNames raw);

  require =
    name:
    if raw ? ${name} then
      raw.${name}
    else
      fail "MISSING_HOST_${lib.toUpper name}" "set `${name}` in the host file passed with --override-input host or linuxHost";

  user =
    let
      value = require "user";
    in
    if builtins.isString value && builtins.match "[a-z_][a-z0-9_.-]*" value != null then
      value
    else
      fail "INVALID_HOST_USER" "`user` must be a short user name";

  home =
    let
      value = require "home";
    in
    if builtins.isString value && lib.hasPrefix "/" value && !(lib.hasSuffix "/" value) then
      value
    else
      fail "INVALID_HOST_HOME" "`home` must be an absolute path without a trailing slash";

  # A total mapping from each supported platform to its system; anything else is
  # a named failure. The pinned nixpkgs no longer supports x86_64-darwin.
  systemOf =
    value:
    if value == "aarch64-darwin" then
      "darwin"
    else if value == "aarch64-linux" then
      "linux"
    else if value == "x86_64-linux" then
      "linux"
    else
      fail "INVALID_HOST_PLATFORM" "`platform` must be aarch64-darwin, aarch64-linux, or x86_64-linux; nixpkgs no longer supports Intel Macs";

  platform =
    let
      value = require "platform";
    in
    if systemOf value == os then
      value
    else
      fail "HOST_PLATFORM_MISMATCH" "this output needs a ${os} host, but `platform` is ${value}";

  development =
    let
      value = require "development";
    in
    if builtins.isBool value then
      value
    else
      fail "INVALID_HOST_DEVELOPMENT" "`development` must be true or false";
in
if unknown != [ ] then
  fail "UNKNOWN_HOST_FIELD" "remove ${lib.concatStringsSep ", " unknown} from the host file"
else
  {
    inherit
      user
      home
      platform
      development
      ;
  }
