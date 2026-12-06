{
  description = "Declarative macOS system, HOME, and development shell for amichne/dotfiles";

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

      # The development shell runs on the Mac and on disposable Linux machines.
      shellSystems = [
        "aarch64-darwin"
        "x86_64-linux"
        "aarch64-linux"
      ];
      pkgsFor = lib.genAttrs shellSystems (
        system:
        import nixpkgs {
          inherit system;
          config = import ./nix/nixpkgs-config.nix { inherit lib; };
        }
      );
      shells = lib.mapAttrs (_: pkgs: import ./nix/shell.nix { inherit pkgs; }) pkgsFor;
      inherit (nixpkgs) lib;
    in
    {
      darwinConfigurations = {
        default = mkDarwin (parseHost (import host));
        ci = mkDarwin fixture;
      };

      devShells = lib.mapAttrs (_: shell: { default = shell.shell; }) shells;

      # A project's own development shell: nix flake init -t github:amichne/dotfiles
      templates.default = {
        path = ./templates/project;
        description = "Project development shell that direnv loads on cd";
      };

      # Container images exist for Linux systems only; build them on Linux.
      packages = lib.mapAttrs (system: pkgs: {
        image = import ./nix/image.nix {
          inherit pkgs;
          environment = shells.${system};
        };
      }) (lib.filterAttrs (_: pkgs: pkgs.stdenv.hostPlatform.isLinux) pkgsFor);

      checks = lib.mapAttrs (
        system: shell:
        {
          shell = shell.check;
          # The project template's shell, evaluated with this flake's nixpkgs.
          template =
            ((import ./templates/project/flake.nix).outputs { inherit nixpkgs; }).devShells.${system}.default;
        }
        // lib.optionalAttrs (system == fixture.platform) {
          ci = self.darwinConfigurations.ci.system;
          layout = import ./nix/checks.nix {
            inherit (self.darwinConfigurations.ci) pkgs;
            system = self.darwinConfigurations.ci;
          };
        }
      ) shells;
    };
}
