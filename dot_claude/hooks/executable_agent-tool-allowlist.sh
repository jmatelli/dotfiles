#!/bin/bash
#
# PreToolUse hook for the qa-tester subagent's other tools, set in its
# frontmatter (matcher "*"; Bash, Edit and Write pass through to their own
# hooks). The qa-tester runs on its own, so this answers for every other
# tool instead of the usual permissions, matching its OpenCode rules
# (dot_config/opencode/agents/qa-tester.md.tmpl):
#   - Read of a .env file (but .env.example), or of credentials (~/.ssh,
#     ~/.aws, ~/.config/gh, ~/.password-store, ~/.gnupg): denied
#   - NotebookEdit: denied (edits go through Edit and Write, whose hook
#     allows test files only)
#   - GitHub MCP tools other than reads (get_, list_, search_, …_read):
#     denied, like gh writes in its shell guard
#   - anything else (Read, Grep, Glob, WebFetch, WebSearch, Agent, Linear,
#     Resend, Neon and other MCP servers…): allowed (permissionDecision
#     "allow"), without asking
# Fails closed: unreadable input blocks.

set -u
export LC_ALL=C
# shellcheck disable=SC2154  # rc is set inside the trap string
trap 'rc=$?; [ "$rc" = 0 ] || exit 2' EXIT

block() {
  echo "BLOCKED by agent-tool-allowlist: $1." >&2
  exit 2
}

decide() {
  jq -nc --arg d "$1" --arg r "qa-tester: $2" \
    '{hookSpecificOutput: {hookEventName: "PreToolUse", permissionDecision: $d, permissionDecisionReason: $r}}'
  exit 0
}

command -v jq >/dev/null || block "jq not found"
INPUT=$(cat)
TOOL=$(printf '%s' "$INPUT" | jq -er '.tool_name | strings') || block "unreadable hook input"

case "$TOOL" in
  Read)
    FILE=$(printf '%s' "$INPUT" | jq -er '.tool_input.file_path | strings') || block "unreadable Read input"
    shopt -s nocasematch
    case "${FILE##*/}" in
      .env.example) ;;
      .env | .env.*) decide deny "${FILE##*/} files may hold secrets: ask the caller for the values you need" ;;
    esac
    case "$FILE" in
      */.ssh/* | */.aws/* | */.config/gh/* | */.password-store/* | */.gnupg/*)
        decide deny "$FILE holds credentials" ;;
    esac
    shopt -u nocasematch
    decide allow "reading files" ;;
  # Bash, Edit and Write: their own hooks decide (this one runs on every tool).
  Bash | Edit | Write) exit 0 ;;
  NotebookEdit) decide deny "the qa-tester edits test files only, through Edit and Write" ;;
  mcp__*[Gg]it[Hh]ub*__get_* | mcp__*[Gg]it[Hh]ub*__list_* | mcp__*[Gg]it[Hh]ub*__search_* | mcp__*[Gg]it[Hh]ub*__*_read)
    decide allow "GitHub reads" ;;
  mcp__*[Gg]it[Hh]ub*) decide deny "$TOOL writes to GitHub: the qa-tester reports, the caller decides" ;;
esac
decide allow "not on its deny list"
