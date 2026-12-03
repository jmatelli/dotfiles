#!/bin/bash
#
# PreToolUse hook (Bash) for the qa-tester subagent, set in its frontmatter.
# The qa-tester runs on its own: every command is allowed
# (permissionDecision "allow", so Claude Code doesn't prompt either) except
# what it must never do, matching its OpenCode deny rules
# (dot_config/opencode/agents/qa-tester.md.tmpl):
#   - git: read verbs only (status, diff, log, show, fetch, checkout and
#     switch of branches, branch listing, worktree add/list, stash
#     list/show, config reads…, and the read aliases of ~/.gitconfig); any
#     other verb is a write, an alias or a typo autocorrect would run
#   - GitHub writes: gh pr/issue writes (checkout and view stay), gh api
#     but GET and GraphQL reads, releases, secrets, variables, workflow
#     runs, repo, label, project, gist, alias, extension and auth changes
#   - deploys and infra: deploy/release/publish through a package manager
#     or runner (npm run deploy, npx wrangler deploy…), deploy CLIs and
#     --prod, terraform/tofu/pulumi, kubectl/helm writes, fly, eas
#     submit/update, fastlane, the cloud CLIs (gcloud, aws, az, doctl)
#   - rewriting sources: --fix, --write, --apply, gofmt -w, go fmt
#   - rm -r of /, anything under ~ or $HOME, . or .. (or above), or *
#   - credentials: ~/.ssh, ~/.aws, ~/.config/gh, ~/.password-store, ~/.gnupg
# The command is split into its parts (on && || ; | and parentheses), each
# checked from its start once VAR=value prefixes and runners (npx, bunx,
# pnpm exec/dlx, yarn exec/dlx, npm exec) are stripped, with quotes and
# backslashes removed and whitespace squeezed. A guardrail against
# mistakes, not a sandbox: the shell can still write files in other ways.
# Fails closed: unreadable input blocks.

set -u
export LC_ALL=C
# shellcheck disable=SC2154  # rc is set inside the trap string
trap 'rc=$?; [ "$rc" = 0 ] || exit 2' EXIT

block() {
  echo "BLOCKED by agent-qa-guard: $1. Carry on without it and say in the report what it left unverified." >&2
  exit 2
}

command -v jq >/dev/null || block "jq not found"
INPUT=$(cat)
COMMAND=$(printf '%s' "$INPUT" | jq -er '.tool_input.command | strings') || block "unreadable hook input"
NORM=$(printf '%s' "$COMMAND" | tr -d "'\"\\\\" | tr -s '[:space:]' ' ')

# Credentials, anywhere in the command.
if printf '%s' "$NORM" | grep -qE -- '(\.ssh|\.aws|\.config/gh|\.password-store|\.gnupg)(/|$| )'; then
  block "the qa-tester doesn't read credentials (~/.ssh, ~/.aws, ~/.config/gh, ~/.password-store, ~/.gnupg)"
fi

# Options between a command and its subcommand: -C dir, -c key=value,
# -R o/r, -n ns, --long, --long=value.
OPTS='( -[^ ]+( [^- ][^ ]*)?)*'
# git's own: -C dir and -c key=value take a value, other dash flags don't
# (so --no-pager log keeps its verb).
GITOPTS='( (-C|-c) [^ ]+| --?[^ ]+)*'
GIT_READ='status|st|diff|df|dc|log|show|fetch|checkout|co|switch|branch|br|worktree|stash|sl|remote|config|rev-parse|rev-list|ls-files|ls-tree|ls-remote|blame|grep|describe|merge-base|shortlog|cat-file|for-each-ref|show-ref|symbolic-ref|reflog|name-rev|range-diff|bisect|check-ignore|check-attr|count-objects|var|version|help|whatchanged|submodule|lfs|notes'
DENIED=(
  # git: the read verbs (and these forms of them) only
  "^git$GITOPTS (checkout|co)( .*)? (\.|\./|--|-f|--force|-p|--patch)( |$)"
  "^git$GITOPTS stash( (push|save|pop|apply|drop|clear|branch|store|create|-[^ ]*)|$)"
  "^git$GITOPTS (branch|br)( .*)? (-[a-zA-Z]*[dDmMcCf]|--delete|--move|--copy|--force|--set-upstream-to|-u)( |$)"
  "^git$GITOPTS worktree (remove|prune|move|lock|unlock|repair)"
  "^git$GITOPTS config( .*)? --(global|system|unset|unset-all|add|replace-all|rename-section|remove-section|edit)"
  "^git$GITOPTS config( -[^ ]+)* [^ -][^ ]* [^ ]"
  "^git$GITOPTS remote (add|remove|rm|rename|set-url|set-head|set-branches|prune|update)"
  "^git$GITOPTS reflog (expire|delete)"
  "^git$GITOPTS notes (add|append|copy|edit|merge|remove|prune)"
  "^git$GITOPTS submodule (add|update|deinit|sync|set-url|set-branch|absorbgitdirs)"
  "^git$GITOPTS lfs (push|lock|unlock|migrate|prune)"
  # GitHub writes
  "^gh$OPTS (pr|issue)$OPTS (merge|close|create|edit|comment|review|reopen|delete|transfer|lock|unlock|pin|unpin|ready|develop|update-branch|revert)"
  "^gh$OPTS (release|secret|variable|alias|ruleset)( |$)"
  "^gh$OPTS auth$OPTS (login|logout|switch|refresh|setup-git|token)"
  "^gh$OPTS workflow$OPTS (run|enable|disable)"
  "^gh$OPTS run$OPTS (rerun|cancel|delete)"
  "^gh$OPTS repo$OPTS (create|delete|edit|archive|unarchive|rename|sync|fork|set-default|deploy-key)"
  "^gh$OPTS (label|project|gist|cache)$OPTS (create|delete|edit|clone|close|copy|item-add|item-edit|item-archive|item-delete|field-create|field-delete|link|unlink|mark-template)"
  "^gh$OPTS extension$OPTS (install|remove|upgrade|create)"
  # deploys and infra
  "^(npm|yarn|pnpm|bun|npx|bunx)( .*)? (deploy|release|publish|promote|rollback|destroy)([: ]|$)"
  "^(netlify|vercel|wrangler|firebase|railway|serverless|sls|cdk|amplify|heroku|render|surge)( .*)? (deploy|publish|promote|rollback|destroy)( |$)"
  "( |^)--prod(=| |$)"
  "^(terraform|tofu)$OPTS (apply|destroy|import|taint|untaint|state)( |$)"
  "^pulumi$OPTS (up|update|destroy|import|refresh|cancel)( |$)"
  "^kubectl$OPTS (apply|create|delete|patch|replace|scale|rollout|edit|set|label|annotate|drain|cordon|uncordon|taint|exec|cp)( |$)"
  "^helm$OPTS (install|upgrade|uninstall|rollback|delete)( |$)"
  "^(fly|flyctl)( |$)"
  "^eas$OPTS (submit|update|deploy)( |$)"
  "^(fastlane|gcloud|aws|az|doctl)( |$)"
  "^make$OPTS (deploy|release|publish)( |$)"
  # rewriting sources
  "( |^)--fix(=| |$)"
  "( |^)--write( |$)"
  "( |^)--apply(-unsafe)?( |$)"
  "^gofmt( .*)? -[a-z]*w"
  "^go fmt( |$)"
  # wiping
  "^rm( .*)? -[a-zA-Z]*[rR][a-zA-Z]*( .*)? (/|~[^ ]*|\\\$HOME[^ ]*|\.|\./|\.\.[^ ]*|\*)( |$)"
)

# One part per line: split on && || ; | and parentheses.
PARTS=$(printf '%s\n' "$NORM" | awk '{ gsub(/&&|\|\||;|\||\(|\)/, "\n"); print }')
while IFS= read -r part; do
  part=$(printf '%s' "$part" | sed -E 's/^ +//; s/ +$//')
  # VAR=value prefixes, then runners that start another program.
  while [[ "$part" =~ ^[A-Za-z_][A-Za-z0-9_]*=[^\ ]*\ (.*)$ ]]; do part=${BASH_REMATCH[1]}; done
  [ -n "$part" ] || continue
  for pattern in "${DENIED[@]}"; do
    if printf '%s' "$part" | grep -qE -- "$pattern"; then
      block "the qa-tester may not run '$part' (matches '$pattern'): no git or GitHub writes, deploys or infra changes, or rewriting sources"
    fi
  done
  runner=$(printf '%s' "$part" | sed -E 's/^(npx|bunx|pnpm (exec|dlx)|yarn (exec|dlx)|npm exec)( -[^ ]+)*( --)? //')
  if [ "$runner" != "$part" ]; then
    for pattern in "${DENIED[@]}"; do
      if printf '%s' "$runner" | grep -qE -- "$pattern"; then
        block "the qa-tester may not run '$runner' (matches '$pattern'): no deploys or infra changes"
      fi
    done
  fi
  # git: read verbs only; anything else is a write, an alias or a typo.
  if [[ "$part" =~ ^git(\ |$) ]]; then
    verb=$(printf '%s' "$part" | sed -E "s/^git$GITOPTS //; s/ .*//")
    [[ "$verb" =~ ^($GIT_READ)$ ]] || [ "$verb" = git ] \
      || block "git $verb isn't a read: the qa-tester runs git's read verbs only (status, diff, log, show, fetch, checkout or switch of a branch…)"
  fi
  # gh api: GET (no method, no fields) and GraphQL reads only.
  if [[ "$part" =~ ^gh(\ -[^\ ]+(\ [^-\ ][^\ ]*)?)*\ api(\ |$) ]]; then
    if [[ "$part" =~ \ api\ graphql(\ |$) ]]; then
      printf '%s' "$part" | grep -qE 'mutation|@|--input|[$`]' \
        && block "gh api graphql: reads only, with an inline query"
    elif printf '%s' "$part" | grep -qE ' (-X|--method|-f|-F|--field|--raw-field|--input)( |=|$)'; then
      block "gh api: GET requests and GraphQL reads only"
    fi
  fi
done <<<"$PARTS"

jq -nc '{hookSpecificOutput: {hookEventName: "PreToolUse", permissionDecision: "allow", permissionDecisionReason: "qa-tester: not on its deny list"}}'
