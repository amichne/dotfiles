{
  description = "Declarative macOS system, Linux HOME, and development shell for amichne/dotfiles";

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
    # The Linux HOME's identity, such as the devbox VM's, kept apart from the
    # Mac's so each output always has a host of its own kind:
    # --override-input linuxHost path:<dir>.
    linuxHost = {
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
      linuxHost,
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

      # A standalone Home Manager HOME for a Linux machine such as the devbox VM.
      mkHome =
        hostConfig:
        home-manager.lib.homeManagerConfiguration {
          pkgs = pkgsFor.${hostConfig.platform};
          extraSpecialArgs = { inherit inputs hostConfig; };
          modules = [
            ./nix/home.nix
            ./nix/linux.nix
          ];
        };

      fixture = parseHost "darwin" (import ./nix/host/ci);
      linuxFixture = system: parseHost "linux" (import ./nix/host/ci-linux // { platform = system; });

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
        default = mkDarwin (parseHost "darwin" (import host));
        ci = mkDarwin fixture;
      };

      # `devbox` writes the VM's identity inside the VM and passes it as linuxHost.
      homeConfigurations.default = mkHome (parseHost "linux" (import linuxHost));

      devShells = lib.mapAttrs (_: shell: { default = shell.shell; }) shells;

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
        }
        // lib.optionalAttrs (system == fixture.platform) {
          ci = self.darwinConfigurations.ci.system;
          layout =
            let
              inherit (self.darwinConfigurations.ci) config pkgs;
            in
            import ./nix/checks.nix {
              inherit pkgs;
              home = config.home-manager.users.${config.system.primaryUser};
              environment = config.environment.variables;
            };
        }
        // lib.optionalAttrs pkgsFor.${system}.stdenv.hostPlatform.isLinux {
          home =
            let
              inherit (mkHome (linuxFixture system)) config pkgs activationPackage;
            in
            pkgs.linkFarm "dotfiles-home-check" [
              {
                name = "activation";
                path = activationPackage;
              }
              {
                name = "layout";
                path = import ./nix/checks.nix {
                  inherit pkgs;
                  home = config;
                  environment = import ./nix/environment.nix { inherit pkgs; };
                };
              }
            ];
        }
      ) shells;
    };
}
