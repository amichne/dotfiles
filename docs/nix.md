# Nix system configuration

The flake builds a macOS system with nix-darwin and Home Manager from inputs pinned in `flake.lock`.
The same lock and host file produce the same system closure.
This is step 1 of the migration: the flake declares the Homebrew inventory, and the layered installer still owns HOME files.

## Layout

- `flake.nix` pins nixpkgs, nix-darwin, and Home Manager and defines two systems.
  `default` reads your host file. `ci` uses the fixture in `nix/host/ci` and is never activated.
- `nix/host.nix` parses a host file into `user`, `home`, `platform`, and `development`.
  A missing or invalid field fails evaluation with a named error, such as `MISSING_HOST_USER`.
- `nix/darwin.nix` sets the primary user and declares Homebrew taps, formulae, and casks.
- `nix/homebrew.json` holds the Homebrew inventory. `tests/test_nix_homebrew.py` fails when it differs from `Brewfile` or `Brewfile.development`.
- `nix/home.nix` is the Home Manager module. It manages no HOME files yet.

## Create the host file

Machine identity stays outside the public inventory.
Create a directory outside the checkout with a `default.nix`:

```nix
{
  user = "your-short-user-name";
  home = "/Users/your-short-user-name";
  platform = "aarch64-darwin"; # or "x86_64-darwin"
  development = true; # also install Brewfile.development
}
```

Get the values with `id -un`, `echo "$HOME"`, and `uname -m`. An `arm64` machine is `aarch64-darwin`.

## Install Nix

Install Nix with the [Determinate installer](https://docs.determinate.systems/).
The configuration sets `nix.enable = false` because that installer owns the Nix daemon and `/etc/nix/nix.conf`.

## Preview and apply

Set `DOTFILES_HOST` to the host directory, then build without activating:

```sh
nix build --no-link --print-out-paths \
  --override-input host "path:$DOTFILES_HOST" \
  "$HOME/dotfiles#darwinConfigurations.default.system"
```

Apply the system. The first run uses `nix run` because `darwin-rebuild` is not installed yet:

```sh
sudo nix run nix-darwin/master#darwin-rebuild -- switch \
  --flake "$HOME/dotfiles#default" \
  --override-input host "path:$DOTFILES_HOST"
```

Later runs use `sudo darwin-rebuild switch` with the same arguments.
Roll back with `sudo darwin-rebuild --rollback`.

Homebrew cleanup is `none`: activation installs missing packages and leaves undeclared ones installed.
Set `homebrew.onActivation.cleanup` to `"check"` after every installed package is declared.

## Check

`nix flake check --no-build --override-input host path:./nix/host/ci` evaluates every system with the fixture host.
Without a host, the check fails with `MISSING_HOST`.
The `Nix` workflow builds `darwinConfigurations.ci.system` on a macOS runner and confirms that the unset host fails with `MISSING_HOST`.

## Update inputs

`nix flake update` moves every input to its newest revision and rewrites `flake.lock`.
Review the lock diff and the CI build before merging.
