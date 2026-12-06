# Home Manager settings for a Linux machine such as the devbox VM. Linux has no
# nix-darwin, so Home Manager supplies the identity and the Zsh environment
# that the macOS system module supplies there.
{
  config,
  lib,
  pkgs,
  hostConfig,
  ...
}:
let
  environment = import ./environment.nix { inherit pkgs; };
  daemonProfile = "/nix/var/nix/profiles/default/etc/profile.d/nix-daemon.sh";
  profiles = "/nix/var/nix/profiles/default ${config.home.profileDirectory}";
  # The empty last entry keeps the system's own terminfo directories.
  terminfo = "${config.home.profileDirectory}/share/terminfo:";
in
{
  home.username = hostConfig.user;
  home.homeDirectory = hostConfig.home;

  # Ghostty on the Mac sets TERM=xterm-ghostty, which Ubuntu does not describe.
  home.packages = [ pkgs.ghostty.terminfo ];

  # .zshenv reads this file when it exists; it stands in for the /etc/zshenv
  # that nix-darwin writes on macOS. The Nix installer's profile script sets the
  # store's certificate and data paths; NIX_PROFILES then names this profile.
  xdg.configFile."zsh/environment.zsh".text = ''
    [[ ! -r ${daemonProfile} ]] || source ${daemonProfile}
    export NIX_PROFILES=${lib.escapeShellArg profiles}
    export TERMINFO_DIRS=${lib.escapeShellArg terminfo}
  ''
  + lib.concatStrings (
    lib.mapAttrsToList (name: value: "export ${name}=${lib.escapeShellArg value}\n") environment
  );

  # `devbox` on the Mac enters the VM through this script, so every session is
  # a Nix Zsh login shell whatever the account's login shell is. DEVBOX_VM
  # makes .zshrc report the directory to the Mac terminal.
  home.file.".local/bin/devbox-login".source = pkgs.writeShellScript "devbox-login" ''
    export SHELL=${lib.getExe pkgs.zsh} DEVBOX_VM=1
    exec "$SHELL" -l "$@"
  '';
}
