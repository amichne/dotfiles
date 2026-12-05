# A Linux container image with the development shell's tools, for agent
# sandboxes that need to start in seconds. It runs as the unprivileged user
# `agent` with a writable home and /tmp, and holds no credentials.
{ pkgs, environment }:
let
  inherit (pkgs) dockerTools lib;
  user = "agent";
  uid = 1000;
  home = "/home/${user}";
  root = pkgs.buildEnv {
    name = "dotfiles-shell-root";
    paths = environment.tools ++ [
      pkgs.coreutils
      pkgs.findutils
      pkgs.gnugrep
      pkgs.gnused
      pkgs.gawk
      pkgs.gnutar
      pkgs.gzip
      pkgs.less
      pkgs.procps
      pkgs.which
    ];
    pathsToLink = [
      "/bin"
      "/share"
    ];
  };
in
dockerTools.streamLayeredImage {
  name = "dotfiles-shell";
  contents = [
    root
    dockerTools.binSh
    dockerTools.usrBinEnv
    dockerTools.caCertificates
    (dockerTools.fakeNss.override {
      extraPasswdLines = [ "${user}:x:${toString uid}:${toString uid}:${user}:${home}:/bin/bash" ];
      extraGroupLines = [ "${user}:x:${toString uid}:" ];
    })
  ];
  fakeRootCommands = ''
    mkdir -p .${home} tmp
    chown ${toString uid}:${toString uid} .${home}
    chmod 1777 tmp
  '';
  config = {
    User = "${toString uid}:${toString uid}";
    WorkingDir = home;
    Cmd = [ "${lib.getExe pkgs.bashInteractive}" ];
    Env = [
      "HOME=${home}"
      "PATH=/bin"
      "LANG=C.UTF-8"
      "JAVA_HOME=${environment.javaHome}"
      "SSL_CERT_FILE=/etc/ssl/certs/ca-bundle.crt"
    ];
  };
}
