#!/bin/bash
#
# PreToolUse hook for the qa-tester subagent's other tools, set in its
# frontmatter (matcher "*"; Bash, Edit and Write pass through to their own
# hooks). The agent inherits the session's tools, so this makes
# them match its OpenCode rules (dot_config/opencode/agents/qa-tester.md.tmpl):
#   - Read, Grep, Glob, TodoWrite and the playwright, chrome-devtools and
#     maestro MCP tools: no decision (the usual permissions apply)
#   - Read of a .env file (but .env.example): denied
#   - anything else (other MCP servers like Linear, Resend, Neon, WebFetch,
#     WebSearch, NotebookEdit, Agent…): asks the user, even if settings
#     allow it, since a page the agent browsed could steer the call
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
    exit 0 ;;
  # Bash, Edit and Write: their own hooks decide (this one runs on every tool).
  Bash | Edit | Write | Grep | Glob | TodoWrite) exit 0 ;;
  mcp__playwright__* | mcp__chrome-devtools__* | mcp__maestro__*) exit 0 ;;
esac
decide ask "$TOOL is outside its own tools (test commands, test files, browser and Maestro), so you approve it"
