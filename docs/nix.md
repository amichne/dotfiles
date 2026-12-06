# Nix system configuration

The flake builds a macOS system with nix-darwin and Home Manager from inputs pinned in `flake.lock`.
The same lock and host file produce the same system closure.
It also provides a [development shell](#development-shell) with the same tools for macOS and Linux.
Command-line tools come from nixpkgs, and Home Manager owns the HOME entries this repository provides.
Homebrew installs only the declared casks and formulae that must stay on Homebrew, and activation removes anything else it installed.

## HOME entries

Each entry links into the flake's store copy of this checkout, so it changes only when you switch to a new revision.

| Entry | Source |
|---|---|
| `~/.zshenv`, `~/.zprofile`, `~/.zshrc` | the files of the same name |
| `~/.local/bin/dotfiles` | `.local/bin/dotfiles` |
| `~/.config/git/config` | an include of `.config/git/config` |
| `~/.config/starship.toml`, `~/.config/nvim/init.lua`, `~/.config/mise/config.toml` | the files of the same name |
| `~/.config/ghostty/config.ghostty` | the Neon Arcade theme, the cursor shader, and an optional `config.local` |
| `~/.config/ghostty/themes/Neon Arcade` | the theme file |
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
- `nix/host.nix` parses a host file into `user`, `home`, `platform`, and `development`.
  A missing or invalid field fails evaluation with a named error, such as `MISSING_HOST_USER`.
- `nix/darwin.nix` sets the primary user, the system Zsh files, the Zsh plugin root, `JAVA_HOME`, and the Homebrew casks.
- `nix/nixpkgs-config.nix` allows unfree packages by name only, for the system and the development shells.
- `nix/packages.json` lists the nixpkgs attributes to install: `core` always, `development` when the host enables it,
  and `macosDevelopment` with `development` on macOS only.
  `nix/packages.nix` selects them for a platform, and `nix/home.nix` installs them in the Home Manager profile.
- `nix/shell.nix` builds the development shell and its check from the same selection.
- `nix/homebrew.json` lists the Homebrew taps, formulae, and casks. See [Homebrew](#homebrew).
- `nix/home.nix` also links the HOME entries below.
- `nix/checks.nix` builds a check over the fixture system:
  - every command in `nix/commands.nix`, both Zsh plugins, the completion directory, and `JAVA_HOME` exist
  - each HOME link resolves into one source tree
  - an interactive Zsh started from the built HOME reports no startup failure

## Shell paths

nix-darwin writes `/etc/zshenv`, which sets `NIX_PROFILES` and `ZSH_PLUGIN_ROOT` for every Zsh.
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

## Project environments

Each project can carry its own development shell, which loads when you `cd` into the project and unloads when you leave.
Home Manager installs [direnv](https://direnv.net/) and [nix-direnv](https://github.com/nix-community/nix-direnv), and `.zshrc` installs the direnv hook.
No VM or container is involved: the project's tools come from the Nix store and are added to the current shell.

Start a project's shell from the template, which writes `flake.nix` and an `.envrc` that holds `use flake`:

```sh
cd <project>
nix flake init -t github:amichne/dotfiles
direnv allow
```

List the project's tools in `packages` in its `flake.nix`.
The first `cd` after a change builds the shell; nix-direnv then caches it in `.direnv/` and registers it as a garbage-collection root, so later entries load from that cache without evaluating Nix.
Add `.direnv/` to the project's `.gitignore`, and commit `flake.nix`, `flake.lock`, and `.envrc`.
direnv runs an `.envrc` only after `direnv allow`, and asks again whenever the file changes.

A project that pins versions in `mise.toml` instead keeps working through mise.
For a project that needs Linux, run its shell in a container on the default Colima profile, or use the [container image](#container-image).

`checks.<system>.template` builds the template's shell with this flake's nixpkgs.

## Check

`nix flake check --no-build --override-input host path:./nix/host/ci` evaluates every system with the fixture host.
Without a host, the check fails with `MISSING_HOST`.
The `Nix` workflow runs the same check with builds on a macOS runner, which builds the fixture system, `checks.aarch64-darwin.layout`, and `checks.aarch64-darwin.shell`.
It also confirms that the unset host fails with `MISSING_HOST`.
Two Linux runners build `checks.x86_64-linux.shell` and `checks.aarch64-linux.shell` and run a command in `nix develop`.

## Update inputs

`nix flake update` moves every input to its newest revision and rewrites `flake.lock`.
Review the lock diff and the CI build before merging.
