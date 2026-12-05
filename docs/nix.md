# Nix system configuration

The flake builds a macOS system with nix-darwin and Home Manager from inputs pinned in `flake.lock`.
The same lock and host file produce the same system closure.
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
  Unfree packages are allowed by name only.
- `nix/packages.json` lists the nixpkgs attributes to install: `core` always, `development` when the host enables it.
  `nix/home.nix` installs them in the Home Manager profile.
- `nix/homebrew.json` lists the Homebrew taps, formulae, and casks. See [Homebrew](#homebrew).
- `nix/home.nix` also links the HOME entries below.
- `nix/checks.nix` builds a check over the fixture system:
  - every declared command, both Zsh plugins, the completion directory, and `JAVA_HOME` exist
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
  platform = "aarch64-darwin"; # or "x86_64-darwin"
  development = true; # also install the development tools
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

## Check

`nix flake check --no-build --override-input host path:./nix/host/ci` evaluates every system with the fixture host.
Without a host, the check fails with `MISSING_HOST`.
The `Nix` workflow runs the same check with builds on a macOS runner, which builds the fixture system and `checks.aarch64-darwin.layout`.
It also confirms that the unset host fails with `MISSING_HOST`.

## Update inputs

`nix flake update` moves every input to its newest revision and rewrites `flake.lock`.
Review the lock diff and the CI build before merging.
