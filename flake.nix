{
  description = "Declarative macOS system and HOME for amichne/dotfiles";

  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixpkgs-unstable";
    nix-darwin.url = "github:nix-darwin/nix-darwin/master";
    nix-darwin.inputs.nixpkgs.follows = "nixpkgs";
    home-manager.url = "github:nix-community/home-manager";
    home-manager.inputs.nixpkgs.follows = "nixpkgs";
    # Machine identity stays outside the public inventory. Replace this input
    # with a local directory: --override-input host path:<dir>.
    host = {
      url = "path:./nix/host/unset";
      flake = false;
    };
  };

  outputs =
    inputs@{
      self,
      nixpkgs,
      nix-darwin,
      home-manager,
      host,
    }:
    let
      parseHost = import ./nix/host.nix { inherit (nixpkgs) lib; };

      mkDarwin =
        hostConfig:
        nix-darwin.lib.darwinSystem {
          specialArgs = { inherit inputs hostConfig; };
          modules = [
            ./nix/darwin.nix
            home-manager.darwinModules.home-manager
          ];
        };

      fixture = parseHost (import ./nix/host/ci);
    in
    {
      darwinConfigurations = {
        default = mkDarwin (parseHost (import host));
        ci = mkDarwin fixture;
      };

      checks.${fixture.platform} = {
        ci = self.darwinConfigurations.ci.system;
        layout = import ./nix/checks.nix {
          inherit (self.darwinConfigurations.ci) pkgs;
          system = self.darwinConfigurations.ci;
        };
      };
    };
}
