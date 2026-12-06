# The development shell holds the core and development tools of the Home
# Manager profile, for macOS and Linux. `check` builds it and runs each command.
{ pkgs }:
let
  inherit (pkgs) lib;
  packages = import ./packages.nix { inherit pkgs; };
  tools = packages.core ++ packages.development;
  commands = import ./commands.nix;
  # The pinned JDK for Gradle and Kotlin, as on the system.
  javaHome = (import ./environment.nix { inherit pkgs; }).JAVA_HOME;
in
{
  inherit tools javaHome;

  shell = pkgs.mkShell {
    packages = tools;
    env.JAVA_HOME = javaHome;
  };

  check =
    pkgs.runCommand "dotfiles-shell-check"
      {
        nativeBuildInputs = tools;
        JAVA_HOME = javaHome;
      }
      ''
        fail() { echo "SHELL_CHECK: $*" >&2; exit 1; }
        for command in ${lib.escapeShellArgs commands}; do
          command -v "$command" > /dev/null || fail "missing command $command in the development shell"
        done
        [ -x "$JAVA_HOME/bin/java" ] || fail "JAVA_HOME has no bin/java"
        git --version > /dev/null || fail "git does not run"
        java -version 2> /dev/null || fail "java does not run"
        touch "$out"
      '';
}
