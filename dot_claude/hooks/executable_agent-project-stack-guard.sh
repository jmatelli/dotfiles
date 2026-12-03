#!/bin/bash
#
# PreToolUse hook for the project-stack agent, set in its frontmatter for
# Bash and the MCP tools it must not use (see the matcher there). It runs unattended (--permission-mode
# bypassPermissions), so this is what stops it from what it must never do,
# matching its OpenCode deny rules (dot_config/opencode/agents/project-stack.md.tmpl):
#   - GitHub MCP tools: all (it uses gh, whose commands are checked here)
#   - tracker MCP tools (Linear, Jira, Notion, Trello…) that delete,
#     archive, trash or close; Notion schema changes, page moves and
#     content replacement (notion-update-page replace_content…);
#     Confluence page writes; the jira/acli/trello CLIs' delete, archive and
#     moves to a done status
#   - pushing outside gh stack: git push, gh issue develop (but --list),
#     gh repo sync
#   - merging, closing or reshaping PRs: gh pr merge|close|create,
#     gh pr edit --base, gh stack merge|unstack|delete|modify
#   - closing, deleting or reshaping issues, boards and the repo: gh issue
#     close|delete|transfer|lock, gh issue edit --remove-project, gh project
#     close|copy|create|delete|edit|field-(create|delete)|item-archive|
#     item-delete|link|unlink|mark-template, gh label delete|edit|clone,
#     gh repo edit|archive|rename|delete, gh release, gh secret,
#     gh variable, gh workflow run|enable|disable, gh alias, gh extension
#     install|remove|upgrade|create
#   - gh api, but GraphQL reads with an inline query (no mutation, no @
#     file, --input, $ or backtick substitution)
#   - destroying work: git branch -D / --delete --force, git stash
#     drop|clear, reset --hard, git clean
#   - skipping the commit hooks: git commit --no-verify / -n
# It matches the command text with quotes and backslashes removed and
# whitespace squeezed, so a PR title naming one of those commands is
# blocked too: the agent passes messages with -F <file>.
# Fails closed: unreadable input blocks.

set -u
export LC_ALL=C
# shellcheck disable=SC2154  # rc is set inside the trap string
trap 'rc=$?; [ "$rc" = 0 ] || exit 2' EXIT

block() {
  echo "BLOCKED by agent-project-stack-guard: $1." >&2
  exit 2
}

command -v jq >/dev/null || block "jq not found"
INPUT=$(cat)
TOOL=$(printf '%s' "$INPUT" | jq -er '.tool_name // "Bash" | strings') || block "unreadable hook input"
case "$TOOL" in
  mcp__*[Gg]it[Hh]ub*) block "project-stack uses gh, not the GitHub MCP server ($TOOL)" ;;
  mcp__*[Dd]elete*|mcp__*[Aa]rchive*|mcp__*[Tt]rash*|mcp__*[Cc]lose*)
    block "project-stack may not delete, archive, trash or close anything in a tracker ($TOOL)" ;;
  mcp__*update-database*|mcp__*update-data-source*|mcp__*create-database*|mcp__*move-pages*)
    block "project-stack may not change a Notion database or move pages ($TOOL)" ;;
  mcp__*createConfluence*|mcp__*updateConfluence*)
    block "project-stack uses the Atlassian server for Jira only ($TOOL)" ;;
  mcp__*notion-update-page*)
    # Properties only: replace_content / replace_content_range overwrite
    # the page body.
    MODE=$(printf '%s' "$INPUT" | jq -r '[.tool_input.data.command, .tool_input.command] | map(strings) | first // ""') \
      || block "unreadable hook input"
    case "$MODE" in
      replace_content*) block "project-stack may not replace a Notion page's content ($TOOL $MODE)" ;;
    esac
    exit 0 ;;
  mcp__*) exit 0 ;;
esac
COMMAND=$(printf '%s' "$INPUT" | jq -er '.tool_input.command | strings') || block "unreadable hook input"

# What the shell would see once quoting is gone: mu''tation, \@file and
# gh 'pr' merge all match. Tabs and repeated spaces become one space.
NORM=$(printf '%s' "$COMMAND" | tr -d "'\"\\\\" | tr -s '[:space:]' ' ')

matches() {
  printf '%s' "$NORM" | grep -qE -- "$1"
}

# Options between a command and its subcommand: -R o/r, --repo o/r,
# -C dir, -c key=value, --long, --long=value.
OPTS='( -[^ ]+( [^- ][^ ]*)?)*'
GIT="git$OPTS"
DENIED=(
  "$GIT push"
  "gh$OPTS pr$OPTS (merge|close|create)"
  "gh$OPTS pr$OPTS edit .*(--base|-B)"
  "gh$OPTS stack$OPTS (merge|unstack|delete|modify)"
  "gh$OPTS issue$OPTS (close|delete|transfer|lock)"
  "gh$OPTS issue$OPTS edit .*--remove-project"
  "gh$OPTS project$OPTS (close|copy|create|delete|edit|field-create|field-delete|item-archive|item-delete|link|unlink|mark-template)"
  "gh$OPTS label$OPTS (delete|edit|clone)"
  "gh$OPTS repo$OPTS (sync|edit|archive|rename|delete)"
  "gh$OPTS (release|secret|variable|alias)( |$)"
  "gh$OPTS workflow$OPTS (run|enable|disable)"
  "gh$OPTS extension$OPTS (install|remove|upgrade|create)"
  '(^|[;&|(] *)(jira|acli) .*(delete|archive|trash)'
  '(^|[;&|(] *)trello .*(delete|archive|close)'
  'git branch (-[a-zA-Z]*D|--delete --force|--force --delete)'
  'git stash (drop|clear)'
  'reset --hard'
  'git clean'
  "$GIT commit.*(--no-verify| -[a-zA-Z]*n( |$))"
)

for pattern in "${DENIED[@]}"; do
  if matches "$pattern"; then
    block "project-stack may not run this (matches '$pattern'); pushes go through gh stack, and merging, closing or deleting PRs, issues, boards and repo settings is the user's job"
  fi
done

# Tracker CLIs: no moving an issue to a done status where the target shows
# in the command (common names only, any case).
if printf '%s' "$NORM" | grep -qiE -- '(^|[;&|(] *)(jira|acli) .*(move|transition).*(done|closed|resolved|complete)'; then
  block "project-stack never moves an issue to a done status: merging the PR does that"
fi

# gh issue develop creates and pushes a branch outside gh stack; --list
# only reads.
if matches "gh$OPTS issue$OPTS develop" && ! matches 'gh issue develop.* --list'; then
  block "project-stack creates branches with gh stack; gh issue develop is for --list only"
fi

# gh api: every call in the command must be a GraphQL read.
if printf '%s' "$NORM" | sed -E 's/gh api graphql( |$)//g' | grep -q 'gh api'; then
  block "project-stack may only read with gh api graphql and an inline query"
fi
if matches 'gh api graphql' && matches 'mutation|@|--input|[$`]'; then
  block "project-stack may only read with gh api graphql and an inline query (no mutation, @file, --input or substitution)"
fi

exit 0
