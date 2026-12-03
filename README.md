# Dotfiles

Install the Zsh setup, Git aliases, Starship prompt, and Neon Arcade theme for Ghostty and Neovim from an ordinary checkout.
Git, uv 0.12.9 or later, and Python 3.12 or 3.13 are needed.

```sh
curl -fsSLo install-dotfiles.sh https://raw.githubusercontent.com/amichne/dotfiles/main/install.sh
/bin/sh install-dotfiles.sh --bootstrap
```

The bootstrap obtains the source in `~/dotfiles` and prints a plan.
Review the destinations. Apply the plan with its printed ID.

```sh
~/dotfiles/install.sh --apply --expected-plan PLAN_ID
```

For an existing development checkout, run `./install.sh` to preview the same installation.
Read [layered setup](docs/home.md#install-from-an-ordinary-checkout) for local overrides, prerequisites, recovery, and removal.
For a clean bare HOME on `main` at `cbe207a`, preview the [migration](docs/home.md#migrate-a-bare-home) with `./install.sh --migrate`.

The source contains:

- `.zshrc` and `.zprofile` for Zsh startup.
- `.config/` for Atuin, mise, Neovim, Starship, Yazi, and the shell helpers.
- `.local/bin/keys` and `.local/bin/shell-prompt` for shortcuts and Git prompt context.
- `.pi/agent/` for public Pi resources and the `/deepen` prompt rewrite command.
- `.local/bin/dotfiles` to update the checkout and reclaim worktrees in explicitly named repositories.
  The installer links it into `~/.local/bin`. Run `dotfiles update`, then `dotfiles update --apply`.

Use ordinary Git in the checkout to review, stage, and commit changes.

Use `ai` to prompt Codex, Copilot, or Claude from a CLI. Use `shell-prompt customize` to change the Starship Git status line.

From the checkout, run `brew bundle install --file Brewfile --no-upgrade` for the core shell tools.
With uv and Python available, `./.local/bin/setup-tools` previews setup.
Use `./.local/bin/setup-tools --apply --strict` to install missing tools and the pinned JDK and Kotlin compiler.
Read [configuration](docs/configuration.md#install-tools), [Pi setup](docs/pi.md), and [AI providers](docs/configuration.md#call-an-ai-provider-from-a-cli).
Read [disposable containers](docs/testing.md) for the same isolated gate on local and cloud Docker workers.
The [repository instructions](docs/repository.md) define ownership and the local gate:

```sh
./scripts/check.sh
```

Credentials, sessions, caches, and machine overrides stay outside the public inventory.
The source does not contain a Git identity or SSH signing key.

This checkout ships no agent guidance. [Slopsentral](https://github.com/amichne/slopsentral)
delivers agent conduct, development standards, procedures, and validators to
every harness, and `~/.config/slopsentral/instructions.md` holds personal
instructions. [`AGENTS.md`](AGENTS.md) only routes agents that change this
checkout to the [repository guide](docs/repository.md). The checkout keeps
maintenance commands in `scripts/`, tests in `tests/`, and guides in `docs/`.
