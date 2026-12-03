# Changelog

Notable changes to these dotfiles, newest first, grouped by month (by year
before 2026), each split into Added, Changed, Fixed and Removed. Pull requests
are linked where there was one; the commit history (`git log`) has the detail.

Versions are date tags (`vYYYY.MM.DD`) on known-good states of `main`, made at
milestones rather than on every change; the heading of the period a tag closes
names it. A tag can be installed instead of `main` (see the README), for
example if `main` is broken when setting up a new machine.

Format inspired by [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## Unreleased

### Added

- **project-stack agent** (OpenCode and Claude Code, Opus): ships a project
  as a stack of PRs, unattended, from Linear, GitHub (parent issue, board,
  milestone or label), Jira, Notion, Trello or any tracker with an MCP
  server or CLI; per-tracker guides in `~/.config/project-stack/trackers/`.
  Project to In Progress, issues into the current cycle or iteration, then
  per issue: In Progress on its branch (`gh stack init`/`add`), implement,
  review (code-reviewer/deep-reviewer, security-auditor and
  performance-optimizer when relevant), handle every finding, `gh stack
  submit`, In Review. Asks only to install `gh stack`, for `gh`'s `project`
  scope, or which project when the name matches several or none was named
  (then it shortlists the most urgent and valuable ones). Pushing outside
  `gh stack`, merging, closing or unstacking PRs, closing or deleting issues
  and boards, deleting, archiving, trashing or closing in a tracker, `gh
  api` writes and deleting work are denied (OpenCode rules, a Claude Code
  guard hook), and covered by `tests/agent-allowlist/`.
- **Herdr `neon-space-picker`** (ctrl+b s, was the Go to… palette): one row
  per space, last focused first, like tmux's choose-session. Enter goes back to
  the tab and pane you last had focused there. ctrl+b w and cmd+p still open
  the Go to… palette with every tab.
- **Herdr space logos**: each space shows its repo's own logo, found among
  the repo's tracked files (app icons first, then favicons, then logos), in
  the spaces list, its rail and both pickers; spaces without one keep their
  number or initial. Local repos only.
- **Herdr `neon-update`**: Herdr and herdr-core updates as a bar above the
  panes ("Herdr 0.1.19 is ready", then Restart and What changed, or Update
  and Open Updates for the core alone), easier to see than Herdr's own pill
  in the corner. × hides it until something newer is ready.
- **Herdr `neon-agent-picker`** (cmd+shift+i): a Go to… palette with every
  agent, grouped by space: spaces with a done agent first, then a blocked
  one, then a working one, then idle spaces (sidebar order among equals).
  Within a space: the ones that finished while you weren't looking first,
  then the ones asking for input, then the ones still working, then the idle
  ones. Type to filter, Enter goes to the agent.
- **Herdr `neon-usage`**: a "Claude usage" block in the sidebar, under the
  agents, with each Claude account's 5h and 7d windows (bar, percentage,
  reset time). The numbers come from the new `claude-usage` script, run every
  2 minutes, which reads each account's Claude Code login from the Keychain
  and shares the OpenCode budget-sidebar's caches, so the rate-limited usage
  endpoint is asked no more often than before.
- **qa-tester agent** (Sonnet) for OpenCode and Claude Code: runs the
  project's lint/type/test commands, finds untested behavior in the current
  change, writes the missing tests, and drives the running app with
  Playwright, Chrome DevTools or Maestro. It runs on its own: nothing asks
  you. Everything is allowed (starting the app and its database, local
  migrations, installs, `curl`, snapshot updates, the web, the Linear,
  Resend and Neon MCP servers) but a deny list, refused without a prompt:
  git writes (git runs its read verbs only, so write aliases and typos
  `help.autocorrect` would run are refused too), GitHub writes, deploys and
  infra changes (package scripts like `npm run deploy` and runners like
  `npx wrangler deploy` included), rewriting sources (`--fix`, `--write`),
  edits to anything but test files (and scratch files in the temp folders;
  not under dot directories but `.maestro/`, `.env*` or chezmoi `dot_*`
  sources; NotebookEdit too), `rm -r` of `/`, `~`, `.` or `..`, `.env` files
  and credentials (`~/.ssh`, `~/.aws`, `~/.config/gh`…).
  In OpenCode, permission rules that allow everything and deny that list
  (only the Linear, Resend, Neon, browser and Maestro MCP servers are
  listed, to keep its first prompt within limits). In Claude Code, three
  hooks that answer allow or deny for every tool instead of the usual
  permissions: `agent-qa-guard.sh` (shell), `agent-edit-allowlist.sh`
  (edits) and `agent-tool-allowlist.sh` (the rest). Covered by
  `tests/agent-allowlist/`, which also checks edit paths and the OpenCode
  MCP action names.
- **Agent allowlist tests in CI**: `tests/agent-allowlist/` runs every
  bypass found so far, per agent, against the Claude Code hook and each
  agent's OpenCode rules, plus malformed input (the hook must block on
  purpose, not by crashing) and the hook's wiring in each agent file. In the
  `checks` workflow, on Ubuntu and macOS (bash 3.2).
- **actionlint and zizmor in CI** (`checks` workflow), pinned versions,
  actionlint checksum-verified. The chezmoi job's script no longer trips
  shellcheck's word-splitting notes.
- **`brew-drift`**: lists formulas and casks installed but not in the
  package list, and listed but not installed (casks under an old name
  count as the listed one). macOS only.
- **gpg-agent cache times** tracked: a passphrase stays cached 5 min after
  last use, 1 h at most (GnuPG's defaults: 10 min, 2 h). Takes effect after
  `gpgconf --reload gpg-agent`.
- **Shell allowlist for the read-only agents in Claude Code**: a `PreToolUse`
  hook in each agent's file (`agent-shell-allowlist.sh`) limits the reviewers
  and the performance-optimizer to git diff/log/show, and the
  security-auditor to those plus its scanners, with plain paths and no extra
  flags after their fixed prefix. It accepts only plain characters, so zsh
  can't expand a command into something else (quotes, `$'…'`, braces, tabs,
  `=(…)`, `*(e:…:)`), and blocks on any error. Before, only the prompt said
  so. OpenCode's rules for the four agents also deny git's global options,
  `GIT_*` variables, quoting, `$` and redirects, and the auditor's get the
  same no-extra-flags rule (checked live in OpenCode). `govulncheck -C` and
  `npm audit --prefix` reach a module below the repo root.
- **trivy ignores the audited repo's `trivy.yaml`** (`--config /dev/null` in
  the auditor's fixed form): a planted one could write files or send results
  elsewhere.
- **git `safe.bareRepository = explicit`**: a bare repo committed inside a
  checkout no longer runs its own config (`gpg.program`, `diff.external`)
  when git runs in it.
- **`secret <entry>`**: the first line of a pass entry, for tokens inside
  commands (`Bearer $(secret team/yaarz/api-token)`), so history keeps the
  `$(secret …)` and not the value. Tab completes entry names. zsh's own
  history now skips commands with a literal token, JWT or password, like
  atuin's, and both keep values that come from `$…`.
- **atuin** for shell history, local only (no account, sync, update checks or
  daemon): ctrl-r searches the current git repo first, then the folder, the
  session and everything, with each command's exit code and duration. The up
  arrow stays zsh's prefix search. It skips commands holding tokens, JWTs or
  passwords, and uses a Neon Tokyo Night theme. Homebrew and Arch; on
  Debian/Ubuntu fzf keeps ctrl-r.
- **security-auditor and performance-optimizer agents** for OpenCode and
  Claude Code. The security-auditor (Opus) traces untrusted input and
  authorization and runs gitleaks (redacted), trivy, semgrep, govulncheck,
  zizmor and the dependency audits. The performance-optimizer (Sonnet) looks
  for N+1 queries, missing indexes, hot-path costs, re-renders and bundle
  size, and says how to measure each fix. Both are read-only and look at the
  current change unless given a path.
- **Herdr `neon-picker`**: the Go to… palette (cmd+p, ctrl+b w, the status
  bar's session pill) names a tab nobody named after the program running in
  it, like the tab bar, instead of by its number. A clone of the shipped
  `picker`, so Herdr updates don't overwrite it.
- **termscp config tracked**: its settings (`config.toml`, a template so the
  SSH config path follows the home directory) and a Neon Tokyo Night
  `theme.toml` matching the prompt, tmux and Herdr. `bookmarks.toml` stays
  ignored: it holds hosts, usernames and passwords.
- **actionlint, git-filter-repo and vhs** in the Homebrew formulas.
- **govulncheck, semgrep and zizmor** in the Homebrew formulas, for the
  security-auditor.
- **CI hardening**: `actions/checkout` pinned to a commit and without the saved
  GitHub token (zizmor's findings), and a Dependabot config that bumps the
  pins weekly, only to releases at least a week old.
- **Agent skills tracked**: the skills CLI's lockfile
  (`~/.agents/.skill-lock.json`) is in the repo, and a `run_onchange` script
  reinstalls the skills it lists that are missing from `~/.agents/skills`,
  for Claude Code and OpenCode.
- **Switch Claude account from the sidebar, per session**: clicking an account
  in the sidebar's "Claude 5h" list moves the session on screen to that login,
  starting with its next prompt, with no restart; other sessions keep their
  account. A server part of the budget-sidebar plugin sets `CLAUDE_CONFIG_DIR`
  before each Claude request to the account of the session making it, and on a
  switch stops that session's `claude` process (OpenCode keeps one alive per
  session between prompts), so the next prompt starts a new one on the new
  account. Subagents and forks follow the session they come from, and the
  choice survives a restart. The list is a radio button (● current, ○ others);
  an account at its weekly limit is greyed out and can't be picked, until its
  reset time has passed.
- **`claude-account`** (alias `clac`, [#30](https://github.com/jmatelli/dotfiles/pull/30)):
  overrides, in the current shell, the Claude account picked by folder:
  `clac personal` in a work folder (e.g. when the work account hits its usage
  limit), `clac work`, `clac auto` to go back to the folder rule.
- **lazygit** shows pull requests for the folder's GitHub account
  ([#29](https://github.com/jmatelli/dotfiles/pull/29)), not gh's active one: a
  `lazygit` wrapper exports `GH_TOKEN` for the account git uses there. An
  explicit `GH_TOKEN` / `GITHUB_TOKEN` is left alone.
- **`herdr-panes`** ([#28](https://github.com/jmatelli/dotfiles/pull/28)):
  Herdr panes get their programs back after a reboot. Herdr restores tabs,
  splits and folders but only a shell in each pane; a launchd agent now
  records each pane's program every 30s and types it back in once the pane is
  a fresh shell. Interactive tools only (nvim, lazygit, OpenCode, Claude
  Code…), never dev servers; agents resume their session.
- **termscp** (SFTP/FTP terminal client) in the Homebrew formulas.
- **SSH servers kept out of the repo**: `~/.ssh/config` includes
  `~/.ssh/config.d/*`, a local untracked folder for private hosts, and
  `~/.ssh/server.template` is the block to copy there for an SFTP server in
  termscp (legacy `aes128-cbc` cipher, password login only).
- **Casks for apps already in use**: `alt-tab`, `ardia`, `brave-browser`,
  `calibre`, `homebrew-app`, `papercut-mobility-print-client`, `sf-symbols`,
  `visual-studio-code`, `zoom`, `zulu@17`.

### Changed

- **chrome-devtools MCP** runs `--isolated` (a fresh profile each time) with a
  1280x800 viewport in OpenCode. In Claude Code the chrome-devtools plugin is
  off: it can't take flags, and it ran a second server next to the one added
  with those flags.
- **Herdr toasts**: a 1 px border, the width of the active pane's, instead of
  2 px.
- **Herdr pickers** (Go to…, agents, spaces) look like the neon sidebars:
  their font and dark background, a cyan bar and name on the selected row,
  and a cyan search field.
- **OpenCode sidebar EAS builds**: a line per kind of build (production,
  then preview, then the rest), the kind being the profile eas.json's
  `extends` chain ends at, with its builds per platform and its variants
  (`s700-preview` extends `preview` → `s700`). Builds of one platform with
  several profiles each show, and wrap instead of being cut off.
- **OpenCode transcript grouping off** (`session.grouping: "none"`): each
  command, edit and thought shows on its own instead of folded into a
  "+ 3 commands, 1 edit…" summary.
- **Claude Code git hook exceptions**: `block-dangerous-git.sh` blocks nothing
  in `~/code/leguin` and lets a plain, standalone `git push` through in
  `~/code/TypeTUI` (force pushes, deletes and chained commands stay blocked).
  The `neon-postgres` plugin is enabled in the Claude Code settings.
- **Homebrew's `shellenv` in `.zshenv`** instead of an untracked
  `~/.zprofile`, so scripts and `zsh -c` get Homebrew too. `.zshrc` still runs
  it again, to put Homebrew back ahead after macOS's `path_helper`.
- **Linear key by folder** for the git-sidebar: `LINEAR_API_KEY` is the work
  workspace key, and `~/.zsh.d/linear-account.zsh` swaps in
  `LINEAR_API_KEY_HEURES` (new in `setup-secrets.sh`) in heures-app, matching
  that project's own Linear MCP server.
- **OpenCode worktrees** go in `<project>/.worktrees/` (ignored by the global
  `~/.gitignore`) instead of OpenCode's data folder, so they keep the
  per-folder MCP servers, Claude account and git identity.
- **OpenCode MCP servers by project**: the global config keeps only the
  servers every project uses. Account-bound ones (Linear, Sentry, Stripe,
  Intercom, PostHog, Resend, Metabase, Neon, Netlify) moved into each
  project's own OpenCode config, with a distinct server name per account.
  GitHub too: each repo's config uses the token of the account that owns it
  (`GITHUB_PERSONAL_ACCESS_TOKEN_JMATELLI`, new in `setup-secrets.sh`, for the
  personal repos).
- **SSH keys only for listed hosts**: `Host *` turns off key login and
  `github.com` turns it back on, so `~/.ssh/id_ed25519` is never offered to
  other servers (termscp follows the same rule). A host that should use the key
  needs `PubkeyAuthentication yes`.
- **lazygit config** moved to `dot_config/lazygit/` (`~/.config/lazygit`) from
  `Library/Application Support/`; on macOS `LG_CONFIG_FILE` points lazygit at
  it. On Linux, where lazygit already reads `~/.config`, the config now
  applies at all.
- **`herdr-panes` launchd agent**: its plist is now a template in
  `.chezmoitemplates/`, written to `~/Library/LaunchAgents` and loaded by its
  `run_onchange` script rather than managed by chezmoi. The repo has no
  `Library/` folder anymore.
- **README** ([#26](https://github.com/jmatelli/dotfiles/pull/26)): screenshots,
  tables and clearer sections.

### Fixed

- **CleanShot X pinned to v4** (the license doesn't cover v5): homebrew-cask's
  `cleanshot` moved to 5.x with no `@4`, so a new
  `run_onchange_before_05-cleanshot-v4-cask` script writes a `cleanshot@4`
  cask (4.8.11, the last v4) into a local `jmatelli/local` tap. It also turns
  off the app's own automatic update checks and replaces an installed 5.x
  cask with this one. `BREW_CASKS` lists `jmatelli/local/cleanshot@4`.
- **OpenCode reviewers could run `git difftool`**: their `git diff*` rule
  also matched `git difftool -x <program>`, which runs any program on the
  work tree. The code-reviewer, deep-reviewer and performance-optimizer now
  use `git diff *` / `git log *` / `git show *`, like the security-auditor.
- **`gh` picks the folder's GitHub account in agent shells too**: `.zshenv`
  now puts `~/.local/bin` first, not only `.zshrc`. Agents and scripts run
  `zsh -c`, which never reads `.zshrc`, so they got Homebrew's `gh` (gh's
  active account) instead of the per-folder wrapper, and had to export a
  token themselves.

### Removed

- **kitty and tmux on macOS** ([#27](https://github.com/jmatelli/dotfiles/pull/27)):
  Herdr is the terminal now. No more kitty cask, kitty config, tmux formula or
  `tmux-to-herdr`; tmux-continuum no longer starts kitty with tmux at login.
  tmux stays on Arch and Debian/Ubuntu.
- **Casks for apps no longer used**: `displaylink`, `elgato-camera-hub`,
  `focusrite-control`, `handbrake-app`, `keka`, `keymapp`.
- **LM Studio and Antigravity `PATH` entries** in `.zshrc`; both apps are gone.
- **glow** from the Homebrew formulas.

## 2026-11 · [v2026.11.16]

### Added

- **CI** ([#24](https://github.com/jmatelli/dotfiles/pull/24)): on every PR and
  push to `main`, gitleaks over the whole history, every chezmoi file rendered
  on Ubuntu and macOS (dry run), shellcheck on the scripts and the rendered
  script templates, and a check that the smoke test answers every install
  question; on PRs touching the install path, `docker-smoke-test.sh` in Ubuntu
  and Arch containers.
- **Second Claude account by folder** ([#23](https://github.com/jmatelli/dotfiles/pull/23)),
  like the git identity: under the projects folder, `CLAUDE_CONFIG_DIR` points
  at `~/.claude-work` (its own login and history, shared settings, agents,
  hooks and plugins); `opencode` runs its own server there so its Claude Agent
  models use the work login; the usage sidebar follows the folder's account.
- **Herdr** pane navigation that wraps around at the edges, like tmux
  ([#22](https://github.com/jmatelli/dotfiles/pull/22)).
- **Herdr** (the desktop terminal app, installed by chezmoi) with tmux-style
  `ctrl-b` keys and a `neon` layout:
  - a tmux-style status bar with tabs as pills, agent state, host and clock;
    tab names without numbers, a spinner on working tabs;
  - Spaces and Agents lists drawn like the tabs, with session titles in Agents;
  - one see-through background for the whole window, rotating every two hours
    through Unsplash night photos of Tokyo, prepared by `herdr-backgrounds`;
  - `ctrl-b h/l` (move tab), `e`/`g` (Files / Changes panels), `b` (sidebar),
    `i` (next background);
  - `tmux-to-herdr`, to recreate tmux sessions, windows and panes in Herdr.
- **Tokyo Night (neon variant)** across the prompt, tmux, Neovim, fzf,
  OpenCode and Herdr; a tmux status bar matching the zsh prompt.
- **OpenCode sidebar**:
  - the branch's Linear issue, or its GitHub issue (`feature/93-…` → #93),
    with a progress bar for sub-issues or the description's checklist, and the
    parent's progress;
  - the branch's PR with CI state and unresolved review threads, and EAS
    builds;
  - pre-commit checks, waiting sessions and subagent review status;
  - account and usage of the selected model's provider (Claude or OpenCode Go),
    with an effort switch (the model's variants) above the usage.
- OpenCode: browser-style session shortcuts; Opus deep-reviewer next to the
  code-reviewer, routed by risk (also in Claude Code).
- Git and `gh` pick the GitHub account per folder (personal / work), through a
  `gh` wrapper and a git credential helper.
- A gitleaks pre-commit hook in this repo (enabled by chezmoi on every clone),
  and gitleaks in the package lists.
- The zsh prompt adapts to the pane width so it never wraps, and drops the
  `jmatelli/` prefix from branch names.
- `gh` in the Arch and Debian package lists.
- `README`: a fresh-machine guide, with an "After the install" checklist.

### Changed

- OpenCode's own tabs are off: each session runs in its own Herdr tab, so
  Herdr shows each as its own agent.
- Node is managed by Volta; zshenv/zshrc cleaned up.
- `layouts/neon.json` is now a chezmoi `modify_` script, as Herdr writes the
  layout back when its background changes.
- Secrets can be added later: `.zshrc` loads `secrets.zsh` only when it exists.

### Fixed

- **macOS install**: ask for the password before Homebrew's non-interactive
  installer, which otherwise aborts on a new Mac; URLs now point at
  `jmatelli/dotfiles`.
- Arch: install `tmux` and `zsh`; the tmux plugins step skips instead of
  aborting the install when tmux is missing (found by the CI smoke test).
- Install OpenCode v2 (`opencode-v2`), not the v1 formula.
- The smoke test answers the work email question, which would have hung it.
- zsh no longer runs `go` during startup.
- Herdr: pane corners concentric with the window's, even spacing around the
  tab bar; `tmux-to-herdr` first panes close on a single exit.
- OpenCode: usage bars aligned at 0% and 100%; the code-reviewer agent runs on
  Claude Agent Sonnet.

### Removed

- Leftover themes and backups; the pinned default model in Claude Code.

## 2026-10

### Added

- Claude Code settings, hooks (blocking dangerous git commands), a status line
  and a reviewer agent; default reasoning effort medium.
- An SSH config for the github.com key and Keychain.
- More Homebrew casks tracked, including the Claude desktop app.

## 2026-09

### Added

- Git: personal and work GitHub identities split by folder.
- Lazygit: a custom command showing the current git identity.
- Neovim: autopairs and JSX/HTML tag closing, mini.clue for key discovery,
  rounded floating windows, `<leader>e` for line diagnostics, quickfix and LSP
  references through fzf-lua, wrapping navigation in fzf-lua pickers, bold
  git-status icons, gopls Goto Implementation without mocks, buffer-delete keys
  and a startup dashboard.
- tmux: zoomed panes flagged on the border.

### Fixed

- Neovim: `gd` follows vtsls imports to their definition; `gr`/`gd`/`gI` kept
  and Nvim's colliding `gr*` defaults removed; the dashboard's Open Oil and
  Find Files; oil.nvim's `<C-p>` opens fzf-lua's Find Files.
- Lazygit config moved to the path it reads on macOS.
- mise pins Go 1.25.

## 2026-08 · [v2026.08.28]

### Added

- Neovim: gotmpl, Terraform and PostgreSQL (dadbod) support; indent guides,
  treesitter text objects, jsonls and yamlls; LSP references through fzf-lua.
- zsh: `tf`/`tfs` detect the package manager and the test runner (vitest or
  jest); `pp`'s projects folder is a chezmoi question.
- `stripe-cli` on macOS.

### Changed

- **The dotfiles are managed by chezmoi**: `install.sh` installs git, the
  native package manager and chezmoi, which applies everything else
  (packages, templates, per-machine questions) on macOS, Arch/Omarchy and
  Debian/Ubuntu.
- **Neovim rebuilt on the native `vim.pack`** and native LSP, dropping
  LazyVim; its lockfile is tracked.
- A Metabase database credential moved out of the tracked config.

### Fixed

- Neovim: folds start open; global `shiftwidth`/`tabstop`; the `gd`/`gr`/`gI`,
  `<leader>cr` and move-line keymaps lost in the rebuild; trimmed fzf-lua keys.
- tmux: TPM and its plugins installed on a fresh machine.
- yazi: the rose-pine-moon flavor after yazi's rename.

### Removed

- The Alacritty and mcphub configs.

## 2025

### Added

- AI tooling configuration (September).
- A `.gitignore`.

### Changed

- Neovim on LazyVim (April); tmux and Neovim configs reorganised.

## 2024 · [v2024.06.07]

### Changed

- A new Neovim config with Copilot, toggleterm, neodev and neotest; zsh
  redone.
- **Everything redone** (June): old configs deleted, a new install script.

## 2023

### Changed

- Neovim on LazyVim; ripgrep configured.

## 2022 · [v2022.12.28]

### Added

- **A Lua Neovim config**: Mason and lspconfig, null-ls for formatters and
  linters, which-key, LSP keymaps, ESLint format on save, diagnostic signs,
  a transparent background.
- **An install script** (bash) with selectable steps: Homebrew packages and
  casks (macOS only), Node, Rust, global npm packages, the Hack font, tmux.
- zsh-z, automatic Node version from `.nvmrc`, git aliases.
- Tokyo Night in Neovim and tmux; an online status in tmux.

### Removed

- The obsolete `nvl.sh` script.

## 2017–2021

### Added

- The first dotfiles: zsh, tmux, Vim/Neovim and git configs, and a setup
  script (2018).

[v2026.11.16]: https://github.com/jmatelli/dotfiles/releases/tag/v2026.11.16
[v2026.08.28]: https://github.com/jmatelli/dotfiles/releases/tag/v2026.08.28
[v2024.06.07]: https://github.com/jmatelli/dotfiles/releases/tag/v2024.06.07
[v2022.12.28]: https://github.com/jmatelli/dotfiles/releases/tag/v2022.12.28
