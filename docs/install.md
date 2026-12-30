# Install

`scripts/bootstrap.sh` installs every command-line tool with [mise](https://mise.jdx.dev/) and links HOME to this checkout.
It needs no root, no package manager, and no daemon, so it works on a managed machine where you cannot use `sudo`.
Rerun it after you pull a change; a second run with nothing to do changes nothing.

## Requirements

- macOS on Apple silicon, or Linux on x86_64 or arm64.
- `git` and `curl` on `PATH`. On macOS, `xcode-select --install` provides Git.
- Zsh as the login shell. macOS ships `/bin/zsh`; on Linux install it with the system package manager.

## Bootstrap

```sh
git clone https://github.com/amichne/dotfiles.git ~/dotfiles
~/dotfiles/scripts/bootstrap.sh
```

The checkout can live anywhere; the links and generated files point at the directory you run it from.
The bootstrap:

1. Installs mise into `~/.local/bin/mise` when it is missing.
   It pins the mise release, and the installer checks the archive against the release's `SHASUMS256.txt`.
2. Runs `mise install --locked` against `.config/mise/config.toml`.
   Every download comes from the URL and checksum recorded in `.config/mise/mise.lock`,
   and mise verifies each tool's signature or attestation where its publisher provides one.
   Tools install under `~/.local/share/mise`.
3. Runs `scripts/home.py link`, which links each HOME entry to the checkout and writes the Ghostty configuration.
4. Runs `scripts/home.py plugins`, which fetches the pinned Zsh plugins into `~/.local/share/dotfiles/zsh-plugins`.
5. Runs `scripts/home.py check`, which reports any entry, plugin, or required command that is missing.

Open a new shell when it finishes.
If GitHub rate-limits the downloads, export a `GITHUB_TOKEN` and rerun.
Behind a TLS-inspecting proxy, point `SSL_CERT_FILE` at the proxy's CA bundle.

## HOME entries

Edits to linked files take effect without a rebuild. Run `scripts/home.py link` to update written and merged files.

| Entry | Kind |
|---|---|
| `~/.zshenv`, `~/.zprofile`, `~/.zshrc` | link |
| `~/.local/bin/dotfiles` | link |
| `~/.config/git/config`, `~/.config/git/message`, `~/.config/git/message.config` | link |
| `~/.config/pull-requests/*.md`, `~/.claude/rules/pull-requests-and-commits.md` | link; [pull requests and commits](configuration.md#pull-requests-and-commits) |
| `~/.config/starship.toml`, `~/.config/nvim/init.lua`, `~/.config/mise/config.toml` | link |
| `~/.config/ghostty/themes/Neon Arcade` | link |
| `~/.pi/agent/…` | a link for each tracked file under `.pi/agent` |
| `~/.pi/agent/settings.json` | merged from `.config/pi/settings.json`; [restore Pi integrations](pi.md#restore-pi) separately |
| `~/.gradle/init.d/cache-retention.init.gradle.kts` | link |
| `~/.config/ghostty/config.ghostty` | written: the theme, the cursor shader, and an optional `config.local` |
| `~/.claude/settings.json` | merged: the top-level keys of `.config/claude/settings.json` replace the same keys; Claude Code keeps every other key |

A merged entry is never moved aside. `link` writes it with the same mode, or `0600` when it creates the file.
If the file is not a JSON object, `link` leaves it alone, reports `merge-target-invalid`, and exits with status 1.

When an entry's path already holds another file, `link` renames it to `<name>.before-dotfiles` and reports it.
If that backup name is also taken, `link` leaves both files alone, reports `backup-occupied`, and exits with status 1.
Merge the files you want to keep, remove the backup, and rerun.

Machine-specific settings stay outside the checkout:

- `~/.zshenv.local` for every shell, `~/.zprofile.local` for path additions, and `~/.zshrc.local` for interactive shells.
- `~/.gitconfig` for the Git identity and private settings.
- `~/.config/ghostty/config.local` for Ghostty.

## Tools

`.config/mise/config.toml` lists every tool at an exact version.
mise installs prebuilt binaries from GitHub releases and the aqua registry, npm packages through Node, and Python tools through uv.
`.config/mise/mise.lock` records the download URL and checksum of each tool for `macos-arm64`, `linux-x64`, and `linux-arm64`,
and `.config/mise/locks/` records the dependency locks of the npm and Python tools.

To add or upgrade a tool, edit its line, then refresh the lock and commit both:

```sh
mise lock --global --platform macos-arm64,linux-x64,linux-arm64
```

`mise upgrade --bump` raises every version to its newest release; review the lock diff before committing.
The `Bootstrap` workflow fails when the lock does not match the tool list.
Run `scripts/bootstrap.sh` again to install the change.

mise provides the Temurin 25 JDK; `mise activate` in `.zshrc` sets `JAVA_HOME` for interactive shells and the programs they start.

## Cloud agent environments

`scripts/cloud-agents.sh` installs the personal Slopsentral plugins in a Claude Code or Codex cloud environment.
For Claude Code it also installs the [pull request and commit rule](configuration.md#pull-requests-and-commits) and its templates.
It also merges the [shared settings](#startup-context) into `~/.claude/settings.json`, which needs `jq`.
It installs no other HOME files and no tools. Add these lines to the environment's setup script, and name each host to set up:

```sh
f=$(mktemp) && curl -fsSL https://raw.githubusercontent.com/amichne/dotfiles/main/scripts/cloud-agents.sh -o "$f" && sh "$f" claude
```

Use `codex` in place of `claude` for a Codex environment, or name both.
The script holds the plugin list and runs Slopsentral's `cloud-setup.sh`, which installs the plugins.
A missing or unsupported host stops the setup with status 64.
A failed download or install step is reported and does not stop the session; set `CLOUD_AGENTS_STRICT=1` to exit with status 1.
The environment saves its disk after setup and uses it for about two days, so a pushed change can arrive that late.
Change the setup script to apply it to the next new session.

### Startup context

A cloud session loads the text of each platform tool and each account skill before the first message.
`.config/claude/settings.json` removes what these sessions do not need:

- `permissions.deny` removes tools. To create an environment, switch to one, or add a credential, use the Claude app.
- `skillOverrides` lists a skill by name only, hides it until you type its name, or turns it off.

On a workstation, the `permissions` key replaces the one in `~/.claude/settings.json`.
Add a permission rule to the tracked file, because the next `scripts/home.py link` removes a rule that only the live file has.

To see what a session loads, run `claude -p /context`. It does not include the platform tools.

## Homebrew extras

On a Mac where Homebrew is installed, `Brewfile` lists what mise cannot supply:
applications and fonts, services with data such as PostgreSQL and Kafka, the Docker client and Colima,
native tools without a portable binary such as ImageMagick and Graphviz, and the GNU tools that shadow macOS commands.
Install them when you want them:

```sh
brew bundle --file ~/dotfiles/Brewfile
```

The shell setup does not require any of these entries, and the bootstrap never runs Homebrew.
`brew bundle` installs what is missing and removes nothing.

## Leave a Nix-managed machine

An earlier version of this repository applied the system with nix-darwin and Home Manager.
To move a machine from that setup:

1. Run `scripts/bootstrap.sh`. It moves each Home Manager link aside to `<name>.before-dotfiles`
   and links the entry to the checkout.
2. Open a new shell and confirm the tools come from mise: `command -v nvim` prints a path under `~/.local/share/mise`.
3. Uninstall nix-darwin, which restores the original `/etc/zshenv` and `/etc/zshrc`:

   ```sh
   sudo nix --extra-experimental-features 'nix-command flakes' run nix-darwin#darwin-uninstaller
   ```

   Homebrew keeps the formulae and casks it installed.
4. Uninstall Nix with `/nix/nix-installer uninstall`.
5. Remove the `*.before-dotfiles` links that point into `/nix/store`.

Steps 3 and 4 need administrator rights; a machine that never had Nix skips this section.
