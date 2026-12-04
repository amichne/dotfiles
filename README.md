# Dotfiles

A Nix flake that builds this Mac's system and HOME: the Zsh setup, Git aliases, Starship prompt, Neovim, and the Neon Arcade theme for Ghostty.
nix-darwin and Home Manager build it from inputs pinned in `flake.lock`, so the same lock and host file produce the same system.

Install Nix with the [Determinate installer](https://docs.determinate.systems/), clone this repository to `~/dotfiles`, and create a host file outside it.
Then apply:

```sh
sudo nix run nix-darwin/master#darwin-rebuild -- switch \
  --flake "$HOME/dotfiles#default" \
  --override-input host "path:$DOTFILES_HOST"
```

Read [Nix system configuration](docs/nix.md) for the host file, previews, updates, and rollback.

The source contains:

- `flake.nix`, `flake.lock`, and `nix/` for the system, packages, HOME entries, and checks.
- `.zshenv`, `.zprofile`, and `.zshrc` for Zsh startup.
- `.config/` for Atuin, Git, Ghostty, mise, Neovim, Starship, Yazi, and the shell helpers.
- `.local/bin/keys` and `.local/bin/shell-prompt` for shortcuts and Git prompt context.
- `.pi/agent/` for public Pi resources and the `/deepen` prompt rewrite command.
- `.local/bin/dotfiles` to reclaim worktrees in explicitly named repositories.

Edit the checkout with ordinary Git, then run `darwin-rebuild switch` to apply a change.

Use `ai` to prompt Codex, Copilot, or Claude from a CLI. Use `shell-prompt customize` to change the Starship Git status line.
Read [configuration](docs/configuration.md), [worktrees](docs/worktrees.md), [Pi setup](docs/pi.md), and [AI providers](docs/configuration.md#call-an-ai-provider-from-a-cli).
Read [disposable containers](docs/testing.md) for the same isolated gate on local and cloud Docker workers.
The [repository instructions](docs/repository.md) define ownership and the local gate:

```sh
./scripts/check.sh
```

Credentials, sessions, caches, and machine overrides stay outside the public inventory.
The source does not contain a Git identity, SSH signing key, user name, or host name.

This checkout ships no agent guidance. [Slopsentral](https://github.com/amichne/slopsentral)
delivers agent conduct, development standards, procedures, and validators to
every harness, and `~/.config/slopsentral/instructions.md` holds personal
instructions. [`AGENTS.md`](AGENTS.md) only routes agents that change this
checkout to the [repository guide](docs/repository.md). The checkout keeps
maintenance commands in `scripts/`, tests in `tests/`, and guides in `docs/`.
