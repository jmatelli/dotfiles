#!/bin/bash
#
# PreToolUse hook (Edit|Write) for the qa-tester subagent, set in its
# frontmatter. It runs on its own, so nothing asks: test files are allowed
# (permissionDecision "allow"), anything else is denied: it reports bugs,
# it doesn't fix production code. The same list is in
# dot_config/opencode/agents/qa-tester.md.tmpl as OpenCode edit rules;
# tests/agent-allowlist/run.py checks both.
#
# Allowed: *.test.*, *.spec.*, *_test.go, and files under __tests__/,
# __snapshots__/, testdata/, test/, tests/, e2e/, .maestro/, below the
# repo the hook's cwd is in (its top level, so a cd into a subproject
# changes nothing); and scratch files under /tmp, /private/tmp,
# /var/folders or /private/var/folders. Denied: anything else, including files under a dot
# directory (but .maestro), a chezmoi dot_ source, node_modules/,
# tests/agent-allowlist/ or elsewhere outside the project. Blocks: unreadable input,
# relative paths, . or .. or empty components, symlinks inside the project
# (the prompt would show the link, not the file written). Fails closed: any
# error blocks.

set -u
export LC_ALL=C
# shellcheck disable=SC2154  # rc is set inside the trap string
trap 'rc=$?; [ "$rc" = 0 ] || exit 2' EXIT

block() {
  echo "BLOCKED by agent-edit-allowlist: $1. Use a plain absolute path inside the project, without symlinks." >&2
  exit 2
}

deny() {
  jq -nc --arg r "qa-tester may only edit test files (and scratch files under /tmp): $1. Report the bug instead of fixing it." \
    '{hookSpecificOutput: {hookEventName: "PreToolUse", permissionDecision: "deny", permissionDecisionReason: $r}}'
  exit 0
}

allow() {
  jq -nc '{hookSpecificOutput: {hookEventName: "PreToolUse", permissionDecision: "allow", permissionDecisionReason: "qa-tester: a test file"}}'
  exit 0
}

command -v jq >/dev/null || block "jq not found"
INPUT=$(cat)
# jq rejects control characters: $(…) would strip a trailing newline, so the
# checks below would see another path than the one written.
NOCNTRL='strings | select(test("[[:cntrl:]]") | not)'
FILE=$(printf '%s' "$INPUT" | jq -er ".tool_input.file_path | $NOCNTRL") || block "unreadable hook input, or control characters in the path"
ROOT=$(printf '%s' "$INPUT" | jq -er ".cwd | $NOCNTRL") || block "no cwd in hook input, or control characters in it"
ROOT=${ROOT%/}
[[ "$FILE" == /* ]] || block "the path must be absolute"
[[ "$ROOT" == /?* ]] || block "the project directory must be absolute"
# The repo's top level: the cwd may be a subproject (front/, server/).
TOP=$(git -C "$ROOT" rev-parse --show-toplevel 2>/dev/null) && [[ "$TOP" == /?* ]] && ROOT=${TOP%/}
case "$FILE/" in
  */./* | */../* | *//*) block "no . or .. or empty components in the path" ;;
esac
# Case-insensitively (macOS): /users/x/proj/src/link/… is still inside
# /Users/x/proj, so its symlinks are checked below.
shopt -s nocasematch
if [[ "$FILE" != "$ROOT"/?* ]]; then
  # Scratch scripts and notes: the temp folders, nothing else outside.
  case "$FILE" in
    /tmp/?* | /private/tmp/?* | /var/folders/?* | /private/var/folders/?*) allow ;;
  esac
  deny "$FILE is outside the project ($ROOT)"
fi
shopt -u nocasematch
REL=${FILE:${#ROOT}+1}
# No symlinks on the way inside the project: a test-named link could point
# anywhere.
DIR=$ROOT
IFS=/ read -r -a PARTS <<<"$REL"
for part in "${PARTS[@]}"; do
  DIR=$DIR/$part
  [ -L "$DIR" ] && block "$DIR is a symlink"
done
# A project, not ~ or / (where test/ and tests/ would match far too much).
[ -e "$ROOT/.git" ] || deny "$ROOT is not a git repository"

# No component that tools load as config or code whatever its name: dot
# directories and files (.git, .github/workflows, .claude, .opencode, .husky,
# .env.test…) except .maestro, chezmoi sources (dot_claude/agents/x.test.md
# would be deployed as an agent), node_modules.
shopt -s nocasematch  # macOS file systems ignore case: .GIT is .git
for part in "${PARTS[@]}"; do
  case "$part" in
    .maestro) ;;
    .* | dot_* | *_dot_* | node_modules) deny "$REL is under $part, which tools load as config or code" ;;
  esac
done
shopt -u nocasematch
# Its own checks.
case "$REL" in
  tests/agent-allowlist/*) deny "$REL is the agents' allowlist tests" ;;
esac

case "$REL" in
  *.test.* | *.spec.* | *_test.go | *__tests__/* | *__snapshots__/* \
    | testdata/* | */testdata/* | test/* | */test/* | tests/* | */tests/* \
    | e2e/* | */e2e/* | .maestro/* | */.maestro/*)
    allow ;;
esac
deny "$REL is not a test file"
