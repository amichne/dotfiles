# Repository instructions

Edit the ordinary checkout of `amichne/dotfiles` with Git. `scripts/bootstrap.sh` installs the pinned tools with mise and links HOME destinations to the checkout, so an edit takes effect in the next shell. Run tests from the checkout with disposable HOME directories.

When writing prose for this repository, use its [writing guide](writing.md).

## Owners

- `AGENTS.md` routes agents that change this checkout to this guide. Slopsentral
  delivers user-scoped agent guidance, and `~/.config/slopsentral/instructions.md`
  holds personal instructions outside the tracked inventory.
- `docs/` holds the guides. Put maintenance commands in `scripts/` and their tests in `tests/`.
  The root `Dockerfile` defines the disposable test environment.
- `.gitignore` owns the default-deny public inventory.
- `.zshenv`, `.zshrc`, and `.zprofile` own shell exports and startup;
  `.config/zsh/functions` owns the autoloaded functions.
- `.config/mise/config.toml` owns the installed tools, `.config/mise/mise.lock` and
  `.config/mise/locks/` their pinned downloads, `scripts/home.py` the HOME entries, the Zsh
  plugins, and the required commands, `scripts/bootstrap.sh` the install order, `scripts/cloud-agents.sh` the Slopsentral
  plugins of cloud agent environments, and `Brewfile` the optional Homebrew extras. Read [Install](install.md).
- `.claude/rules/pull-requests-and-commits.md` owns how pull requests and commits are written,
  `.config/pull-requests` the description templates, and `.config/git/message` the commit template.
- `.local/bin/keys` owns the shortcut browser; `.config/shell-prompt` owns Git
  prompt context.
- `.local/bin/dotfiles` runs worktree reclaim.
- `.pi` contains public Pi resources. `.local/bin/ai` owns text requests to the native AI providers.
  Slopsentral owns development standards, validators, and skills.
- Private instructions, hooks, credentials, sessions, and
  `.dotfiles/controlled-english.md` stay outside the tracked inventory.

## Change workflow

1. Examine `git status` and preserve unrelated changes.
2. Stage each intended path. A new public path must match the inventory in `.gitignore`.
3. Review the staged diff before committing.

## Rules

Keep configuration data inert. Parse external values once into constrained
values. Keep expected failures finite and preserve native command failures. Do
not bypass type analysis, data parsing, dependency errors, or shell lint. Shell
startup must not access the network, install software, prompt, or export
credentials; a missing dependency produces a named failure. Load only the two
named system Zsh packages from reviewed physical package roots.

## Checks

Tests use disposable HOME and XDG directories without host credentials; never
replace live HOME files from a test. Run `scripts/check.sh` for Ruff,
strict Pyright, pytest, shell syntax, ShellCheck, Node tests, data parsing, and
the documentation build. Each portable Python command needs its adjacent uv lock.
The `Bootstrap` workflow installs the locked tools into an empty HOME on macOS and Linux,
starts an interactive Zsh, and fails when `mise.lock` does not match the tool list.

Do not install, publish, or change remotes without explicit authorization.
