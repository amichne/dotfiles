# Parse a raw host attribute set into the one shape the modules consume.
# Each failure names the field and how to supply it.
{ lib }:
raw:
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
      fail "MISSING_HOST_${lib.toUpper name}" "set `${name}` in the host file passed with --override-input host";

  user =
    let
      value = require "user";
    in
    if builtins.isString value && builtins.match "[a-z_][a-z0-9_.-]*" value != null then
      value
    else
      fail "INVALID_HOST_USER" "`user` must be a macOS short user name";

  home =
    let
      value = require "home";
    in
    if builtins.isString value && lib.hasPrefix "/" value && !(lib.hasSuffix "/" value) then
      value
    else
      fail "INVALID_HOST_HOME" "`home` must be an absolute path without a trailing slash";

  # A total mapping over the supported platforms; anything else is a named failure.
  # The pinned nixpkgs no longer supports x86_64-darwin.
  platform =
    let
      value = require "platform";
    in
    if value == "aarch64-darwin" then
      "aarch64-darwin"
    else
      fail "INVALID_HOST_PLATFORM" "`platform` must be \"aarch64-darwin\"; nixpkgs no longer supports Intel Macs";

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
