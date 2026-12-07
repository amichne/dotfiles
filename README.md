# Dotfiles

The Zsh setup, Git aliases, Starship prompt, Neovim, and the Neon Arcade theme for Ghostty, with every command-line tool pinned.
mise installs the tools into your home directory and `scripts/bootstrap.sh` links HOME to this checkout,
so it needs no root and works on a managed machine.

```sh
git clone https://github.com/amichne/dotfiles.git ~/dotfiles
~/dotfiles/scripts/bootstrap.sh
```

Read [Install](docs/install.md) for the HOME entries, adding a tool, and the optional Homebrew extras.

The source contains:

- `.config/mise/config.toml` and `mise.lock` for the pinned tools, `scripts/home.py` for the HOME entries, and `Brewfile` for the optional Homebrew extras.
- `.zshenv`, `.zprofile`, and `.zshrc` for Zsh startup.
- `.config/` for Atuin, Git, Ghostty, mise, Neovim, Starship, Yazi, and the shell helpers.
- `.local/bin/keys` and `.local/bin/shell-prompt` for shortcuts and Git prompt context.
- `.pi/agent/` for public Pi resources and the `/deepen` prompt rewrite command.
- `.local/bin/dotfiles` to reclaim worktrees in explicitly named repositories.

Edit the checkout with ordinary Git; a linked file takes effect in the next shell. Rerun `scripts/bootstrap.sh` after a tool list change.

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
