# Nix system configuration

The flake builds a macOS system with nix-darwin and Home Manager from inputs pinned in `flake.lock`.
The same lock and host file produce the same system closure.
It also builds the same HOME for Linux, which the [devbox VM](#linux-vm-devbox) uses, and a [development shell](#development-shell) with the same tools for macOS and Linux.
Command-line tools come from nixpkgs, and Home Manager owns the HOME entries this repository provides.
Homebrew installs only the declared casks and formulae that must stay on Homebrew, and activation removes anything else it installed.

## HOME entries

Each entry links into the flake's store copy of this checkout, so it changes only when you switch to a new revision.

| Entry | Source |
|---|---|
| `~/.zshenv`, `~/.zprofile`, `~/.zshrc` | the files of the same name |
| `~/.local/bin/dotfiles` | `.local/bin/dotfiles` |
| `~/.local/bin/devbox` (macOS) | `.local/bin/devbox`; see [Linux VM (devbox)](#linux-vm-devbox) |
| `~/.config/git/config` | an include of `.config/git/config` |
| `~/.config/starship.toml`, `~/.config/nvim/init.lua`, `~/.config/mise/config.toml` | the files of the same name |
| `~/.config/ghostty/config.ghostty` (macOS) | the Neon Arcade theme, the cursor shader, `devbox terminal` as the command, and an optional `config.local` |
| `~/.config/rex/devbox.lua` (macOS) | `.config/rex/devbox.lua`, which Rex's `init.lua` loads |
| `~/.config/ghostty/themes/Neon Arcade` (macOS) | the theme file |
| `~/.config/zsh/environment.zsh` (Linux) | the Nix environment that nix-darwin sets on macOS; see [Shell paths](#shell-paths) |
| `~/.local/bin/devbox-login` (Linux) | the entry script for `devbox`; it starts the Nix Zsh as a login shell |
| Ghostty's terminfo (Linux) | `pkgs.ghostty.terminfo`, so the VM knows `TERM=xterm-ghostty` |
| `~/.pi/agent/…` | each file under `.pi/agent` |
| `~/.gradle/init.d/cache-retention.init.gradle.kts` | the file of the same name |

Machine-specific settings stay outside the store:

- `~/.zshenv.local` for every shell, `~/.zprofile.local` for path additions, and `~/.zshrc.local` for interactive shells.
- `~/.gitconfig` for the Git identity and private settings.
- `~/.config/ghostty/config.local` for Ghostty.

On the first switch, Home Manager renames an existing file that it would replace to `<name>.before-nix`.
Move any personal lines from those copies into the files above.

## Layout

- `flake.nix` pins nixpkgs, nix-darwin, and Home Manager and defines two systems.
  `default` reads your host file. `ci` uses the fixture in `nix/host/ci` and is never activated.
  `homeConfigurations.default` builds a standalone Home Manager HOME from the separate `linuxHost` input.
- `nix/host.nix` parses a host file into `user`, `home`, `platform`, and `development`.
  A missing or invalid field fails evaluation with a named error, such as `MISSING_HOST_USER`.
  `platform` is `aarch64-darwin` for the system (`host`), or `aarch64-linux` or `x86_64-linux` for the Linux HOME (`linuxHost`);
  a host file of the other kind fails with `HOST_PLATFORM_MISMATCH`.
- `nix/darwin.nix` sets the primary user, the system Zsh files, and the Homebrew casks.
- `nix/environment.nix` holds `JAVA_HOME` and the Zsh plugin root, which nix-darwin and `nix/linux.nix` export.
- `nix/linux.nix` sets the Linux user and home, and writes `environment.zsh` and `devbox-login`.
- `nix/nixpkgs-config.nix` allows unfree packages by name only, for the system and the development shells.
- `nix/packages.json` lists the nixpkgs attributes to install: `core` always, `development` when the host enables it,
  and `macosDevelopment` with `development` on macOS only.
  `nix/packages.nix` selects them for a platform, and `nix/home.nix` installs them in the Home Manager profile.
- `nix/shell.nix` builds the development shell and its check from the same selection.
- `nix/homebrew.json` lists the Homebrew taps, formulae, and casks. See [Homebrew](#homebrew).
- `nix/home.nix` also links the HOME entries below.
- `nix/checks.nix` builds a check over a fixture HOME: the macOS system's, and the Linux HOME from `nix/host/ci-linux`:
  - every command in `nix/commands.nix`, both Zsh plugins, the completion directory, and `JAVA_HOME` exist
  - each HOME link resolves into one source tree
  - on Linux, `environment.zsh` exports `NIX_PROFILES`, `JAVA_HOME`, and `ZSH_PLUGIN_ROOT`, and `devbox-login` exists
  - an interactive Zsh started from the built HOME reports no startup failure

## Shell paths

nix-darwin writes `/etc/zshenv`, which sets `NIX_PROFILES` and `ZSH_PLUGIN_ROOT` for every Zsh.
Linux has no nix-darwin: Home Manager writes `~/.config/zsh/environment.zsh` with the same variables, and `.zshenv` reads it when it exists.
The system Zsh files skip completion and the prompt; `.zshrc` owns both.
`.zprofile` orders `PATH` as Nix profiles, Homebrew, `~/.local/bin`, then mise shims.
`.zshrc` searches the Nix profiles' `share` directories before the Homebrew and system ones.

To make the Nix Zsh your login shell, run `chsh -s /run/current-system/sw/bin/zsh` once after the first switch.

## Create the host file

Machine identity stays outside the public inventory.
Create a directory outside the checkout with a `default.nix`:

```nix
{
  user = "your-short-user-name";
  home = "/Users/your-short-user-name";
  platform = "aarch64-darwin";
  development = true; # also install the development tools
}
```

Get the values with `id -un` and `echo "$HOME"`.
`platform` must be `aarch64-darwin`, which `uname -m` reports as `arm64`.
The pinned nixpkgs no longer supports Intel Macs (`x86_64-darwin`).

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

nix-darwin manages `/etc/zshenv`, `/etc/zshrc`, and `/etc/bashrc`.
If the first switch stops because one of them has unrecognized content, such as the Nix installer's hook,
rename it as the message says, for example `sudo mv /etc/zshrc /etc/zshrc.before-nix-darwin`, and run the switch again.

Later runs use `sudo darwin-rebuild switch` with the same arguments.
Roll back with `sudo darwin-rebuild --rollback`.

## Homebrew

Homebrew keeps what Nix should not or cannot install:

- GUI applications and fonts, as casks.
- Services with data under the Homebrew prefix: PostgreSQL 16, Kafka, ZooKeeper, Unbound, and Colima.
- Tools whose nixpkgs build would shadow a macOS command or change its behavior:
  GNU `coreutils` and `sed`, keg-only `curl` and `zlib`, the four `python@` versions,
  and the GnuPG and `pinentry-mac` pair.
- Libraries, tap-only tools, and formulae that nixpkgs lacks or has removed.

Activation runs `brew bundle` with `cleanup = "uninstall"`.
It uninstalls every formula and cask that `nix/homebrew.json` does not declare and is not a dependency of a declared one,
and it untaps undeclared taps. It does not remove cask data.
A tool installed with `brew install` disappears at the next switch; declare it in `nix/packages.json`, or in `nix/homebrew.json` when it must stay on Homebrew.

## Development shell

`devShells.<system>.default` holds the `core` and `development` tools and sets `JAVA_HOME`.
It exists for `aarch64-darwin`, `x86_64-linux`, and `aarch64-linux`; it needs no host file.
On Linux it omits `macosDevelopment`.
Pinned nixpkgs gives the same versions on each system, except where nixpkgs packages a platform differently,
such as the Temurin binary on `aarch64-linux`.

```sh
nix develop "$HOME/dotfiles"
nix develop github:amichne/dotfiles --command bash -c 'git --version && java -version'
```

`checks.<system>.shell` builds the shell and confirms that every command in `nix/commands.nix` runs.

### Run the shell on a disposable Linux machine

Use a standard image such as Ubuntu LTS, with at least 2 vCPU, 4 GB of memory, and 30 GB of disk; the Nix store grows quickly.

1. Install Nix with the [Determinate installer](https://docs.determinate.systems/), which turns on flakes.
   Open a new shell so the Nix paths load.
2. Open the shell from the pushed revision:

   ```sh
   nix develop github:amichne/dotfiles
   ```

   For a script or agent, run one command instead:

   ```sh
   git clone https://github.com/amichne/dotfiles.git dotfiles && cd dotfiles
   nix develop --command bash -c '<build or test command>'
   ```

The machine reads only pushed commits, so commit `flake.nix` and `flake.lock` and push them first.
Most tools download from cache.nixos.org; an uncached package builds from source.
The repository runs no binary cache of its own: on Linux, only the `acli` wrapper and this flake's own derivations build locally.
For a start in seconds, use the [container image](#container-image).

For an agent environment:

- Do not forward your SSH agent or copy personal credentials to the machine.
- Give each task a limited, short-lived token.
- Delete the machine after use, and rebuild it from the flake instead of repairing it.

### Container image

`packages.x86_64-linux.image` and `packages.aarch64-linux.image` stream a container image for agent sandboxes that must start in seconds.
It holds the development shell's tools, the core POSIX utilities, and CA certificates, and sets `JAVA_HOME`.
It runs as the unprivileged user `agent` (UID 1000) in `/home/agent`, and contains no Nix and no credentials.

Build it on Linux; macOS cannot build Linux images without a Linux builder:

```sh
"$(nix build --no-link --print-out-paths .#packages.x86_64-linux.image)" | docker image load
```

The `Image` workflow builds the image on x86_64 and arm64 runners whenever the flake or `nix/` changes,
runs every command in `nix/commands.nix` inside it, and, on `main`, publishes
`ghcr.io/amichne/dotfiles-shell:<commit>` and `:latest` for both architectures:

```sh
docker run --rm -it ghcr.io/amichne/dotfiles-shell:latest
```

The package is public, so pulling it needs no login.

On Linux, `acli` runs inside a bubblewrap sandbox, which needs user namespaces that a container may not allow.

## Linux VM (devbox)

`devbox` runs your shells on Linux on the Mac.
It creates a Colima VM, installs Nix in it, and applies `homeConfigurations.default`, so the VM has this HOME and these tools.
It is a persistent Linux workstation; for a throwaway environment, use the [container image](#container-image).

Colima comes from the Homebrew casks. Set `DEVBOX_MOUNT` to the one directory the VM may read and write, then create the VM:

```sh
export DEVBOX_MOUNT=~/code   # put this in ~/.zshenv.local to keep it
devbox create
```

`devbox create` starts the Colima profile `devbox` with these settings:

- 4 CPUs, 8 GiB of memory, and a 60 GiB disk.
  Set `DEVBOX_CPUS`, `DEVBOX_MEMORY`, and `DEVBOX_DISK` to change them before creation.
- `DEVBOX_MOUNT` shared read-write at the same path. The VM cannot see the rest of HOME, `~/.ssh`, or your credentials.
- A Docker runtime inside the VM. The `default` profile stays the active Docker context.
- No change to `~/.ssh/config`, and no SSH agent forwarding.

It then runs `scripts/devbox-provision.sh` in the VM.
That script installs Nix with the Determinate installer if it is missing,
writes the VM's host file to `~/.config/dotfiles-host` in the VM, and builds and activates the Home Manager configuration.

| Command | Effect |
|---|---|
| `devbox` | Start the VM if it is stopped, and open a Nix Zsh login shell. Under `DEVBOX_MOUNT`, the shell starts in the same directory; elsewhere, in the VM's HOME. |
| `devbox terminal` | The same, for a terminal's new windows, tabs, and panes; see [Terminals](#terminals). |
| `devbox switch` | Apply the configuration again from `DEVBOX_FLAKE`, by default `github:amichne/dotfiles`. The VM reads only pushed commits from GitHub; to test a local change, set `DEVBOX_FLAKE=git+file://<checkout>` for a checkout under `DEVBOX_MOUNT`. |
| `devbox stop` | Stop the VM. |
| `devbox delete` | Delete the VM and its disk. Recreate it instead of repairing it. |

The VM's HOME is Lima's guest home, such as `/home/<user>.guest`, not the Mac HOME.
Put VM-only settings in its `~/.zshenv.local`, `~/.zprofile.local`, and `~/.zshrc.local`.

### Terminals

New Ghostty windows, tabs, and splits, and new Rex tabs and splits, run `devbox terminal`:

- When the `devbox` VM does not exist, it opens a Mac login shell, so a Mac without the VM works as before.
- When the VM exists, it starts the VM if needed and opens the VM shell.
  If it cannot, for example because Colima is not on `PATH` or the VM has no HOME yet, it prints the named error and opens a Mac login shell.
- Set `DEVBOX_TERMINAL=off` in `~/.zshenv.local` to open Mac shells while the VM exists.

In the VM, `.zshrc` reports the directory with OSC 7, so a new tab or split starts in the same directory when it is under `DEVBOX_MOUNT`.
Ghostty's terminfo is part of the Linux HOME.

Ghostty reads `command` from the generated `config.ghostty`.
Rex has no setting for the program of a new pane, so `.config/rex/devbox.lua` defines the actions `devbox_tab` and `devbox_split`.
Bind them in Rex's `init.lua`, which stays outside the public inventory:

```lua
local ok, devbox = pcall(require, "devbox")
if ok then devbox.setup({ tab = "cmd+n", split = "shift+cmd+enter" }) end
```

Rex's new-window key, tab button, and menu items still open a Mac shell.

## Check

`nix flake check --no-build --override-input host path:./nix/host/ci --override-input linuxHost path:./nix/host/ci-linux` evaluates every system with the fixture hosts.
Without a host, the check fails with `MISSING_HOST`.
The `Nix` workflow runs the same check with builds on a macOS runner, which builds the fixture system, `checks.aarch64-darwin.layout`, and `checks.aarch64-darwin.shell`.
It also confirms that the unset host fails with `MISSING_HOST`.
Two Linux runners build `checks.<system>.shell` and `checks.<system>.home` for `x86_64-linux` and `aarch64-linux`, and run a command in `nix develop`.

## Update inputs

`nix flake update` moves every input to its newest revision and rewrites `flake.lock`.
Review the lock diff and the CI build before merging.
