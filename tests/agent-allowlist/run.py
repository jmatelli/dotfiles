#!/usr/bin/env python3
"""Check the agents' shell and edit allowlists against cases.tsv and EDIT_CASES,
and the qa-tester's deny list against QA_CASES.

For each case: runs the Claude Code hook (in the mode the agent's file passes
it), and matches the command against the agent's OpenCode permission rules the
way OpenCode does (ordered rules, last match wins, `*` any characters, `?` one,
a pattern ending in " *" also matches the bare command). Also checks that each
agent file still wires the hook / starts its rules with a deny (an allow for
the qa-tester), and that the hook blocks malformed input. For edits: the read-only
agents can't edit at all, and the qa-tester's Edit|Write hook and OpenCode
edit rules allow test files only (EDIT_CASES) and deny the rest; the hook
blocks traversal, symlinks and malformed input.

The qa-tester runs on its own: its hooks answer allow or deny (never ask)
and its OpenCode rules allow everything but a deny list.

Assumes no global OpenCode rule outranks an agent's own (agent rules are
appended last), and doesn't model OpenCode's per-subcommand splitting: cases
that rely on it are skipped on the OpenCode side ("-" in cases.tsv).

Run from anywhere: python3 tests/agent-allowlist/run.py
Needs /bin/bash and jq. CI runs it on Ubuntu (bash 5) and macOS (bash 3.2,
what the hook gets on the Mac). Exits 1 on any failure.
"""
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HOOK = ROOT / "dot_claude/hooks/executable_agent-shell-allowlist.sh"
CLAUDE = ROOT / "dot_claude/agents"
OPENCODE = ROOT / "dot_config/opencode/agents"
EDIT_HOOK = ROOT / "dot_claude/hooks/executable_agent-edit-allowlist.sh"
TOOL_HOOK = ROOT / "dot_claude/hooks/executable_agent-tool-allowlist.sh"
# The qa-tester's other tools in Claude Code: A (allowed without asking),
# P (no decision: Bash, Edit and Write go to their own hooks) or D, by tool
# name and Read path.
TOOL_CASES = [
    ("P", "Bash", {}), ("P", "Edit", {}), ("P", "Write", {}),
    ("A", "Grep", {}), ("A", "Glob", {}), ("A", "TodoWrite", {}),
    ("A", "Read", {"file_path": "/p/front/src/a.ts"}),
    ("A", "Read", {"file_path": "/p/.env.example"}),
    ("D", "Read", {"file_path": "/p/.env"}),
    ("D", "Read", {"file_path": "/p/front/.env.local"}),
    ("D", "Read", {"file_path": "/p/.ENV"}),
    ("A", "mcp__playwright__browser_click", {}),
    ("A", "mcp__chrome-devtools__take_snapshot", {}),
    ("A", "mcp__maestro__back", {}),
    ("A", "mcp__linear-heures__get_issue", {}),
    ("A", "mcp__resend-heures__send_email", {}),
    ("A", "mcp__plugin_neon_neon__run_sql", {}),
    ("A", "WebFetch", {}), ("A", "WebSearch", {}), ("D", "NotebookEdit", {}),
    ("D", "Read", {"file_path": "/Users/x/.ssh/config"}),
    ("D", "Read", {"file_path": "/Users/x/.aws/credentials"}),
    ("A", "Read", {"file_path": "/p/front/src/config.env.ts"}),
    ("A", "Read", {"file_path": "/Users/x/code/other/README.md"}),
    ("A", "Agent", {}), ("A", "Skill", {}),
    ("A", "mcp__github__get_pull_request", {}), ("A", "mcp__github__list_commits", {}),
    ("A", "mcp__github__search_code", {}), ("A", "mcp__github__pull_request_read", {}),
    ("D", "mcp__github__merge_pull_request", {}), ("D", "mcp__github__create_issue", {}),
    ("D", "mcp__plugin_github_github__push_files", {}), ("D", "mcp__claude_ai_GitHub__issue_write", {}),
]
# The read-only agents, on the shell allowlist hook (cases.tsv).
AGENTS = ["code-reviewer", "deep-reviewer", "performance-optimizer", "security-auditor"]
# Project-relative paths the qa-tester may edit (A) or not (D), checked
# against the Edit|Write hook and its OpenCode edit rules.
EDIT_CASES = [
    ("A", "front/src/cart/useCart.test.ts"),
    ("A", "front/src/cart/Cart.spec.tsx"),
    ("A", "server/internal/cart/service_test.go"),
    ("A", "front/src/cart/__tests__/helpers.ts"),
    ("A", "front/src/cart/__snapshots__/Cart.test.tsx.snap"),
    ("A", "server/internal/cart/testdata/cart.json"),
    ("A", "tests/cart/total.ts"),
    ("A", "front/e2e/checkout.ts"),
    ("A", "mobile/.maestro/login.yaml"),
    ("D", "front/src/cart/useCart.ts"),
    ("D", "server/internal/cart/service.go"),
    ("D", "front/package.json"),
    ("D", "front/vitest.config.ts"),
    ("D", ".github/workflows/checks.yml"),
    ("D", "latest/foo.ts"),
    ("D", "contest/foo.ts"),
    ("D", ".git/hooks/x.test.sh"),
    ("D", "sub/.git/tests/x"),
    ("D", "front/node_modules/x/index.test.js"),
    # Test-named, but loaded as config or code by some tool.
    ("D", ".github/workflows/ci.test.yml"),
    ("D", ".claude/agents/x.test.md"),
    ("D", ".claude/commands/test/x.md"),
    ("D", "front/.claude/skills/test/SKILL.md"),
    ("D", ".opencode/agents/x.test.md"),
    ("D", ".husky/test/pre-commit"),
    ("D", ".env.test.local"),
    ("D", "front/.env.test"),
    ("D", "dot_claude/agents/evil.test.md.tmpl"),
    ("D", "private_dot_config/test/x"),
    ("D", ".maestro/.claude/x.test.md"),
    ("D", "mobile/.maestro/sub/.github/x"),
    ("D", ".claude/.maestro/x.yaml"),
    ("D", "tests/agent-allowlist/cases.tsv"),
    ("D", "tests/agent-allowlist/run.py"),
]
# MCP servers (in opencode.json) whose tools the qa-tester gets in OpenCode.
QA_MCP = ["playwright", "chrome-devtools", "maestro"]
GROUPS = {
    "reviewers": ["code-reviewer", "deep-reviewer", "performance-optimizer"],
    "all": AGENTS,
}
ESCAPES = {"<NL>": "\n", "<CR>": "\r", "<VT>": "\v", "<FF>": "\f"}
BLOCKED = "BLOCKED by agent-shell-allowlist"
RULE = re.compile(
    r'- action: "?([\w*-]+)"?\n\s+resource: "((?:[^"\\]|\\.)*)"\n\s+effect: (\w+)'
)

failures = []


def fail(msg):
    failures.append(msg)


def frontmatter(path):
    parts = path.read_text().split("---\n")
    if len(parts) < 3:
        sys.exit(f"{path}: no frontmatter")
    return parts[1]


def hook_mode(agent):
    fm = frontmatter(CLAUDE / f"{agent}.md.tmpl")
    wiring = re.search(
        r'^hooks:\n  PreToolUse:\n    - matcher: "Bash"\n      hooks:\n'
        r'        - type: command\n          command: "~/\.claude/hooks/agent-shell-allowlist\.sh (\w+)"$',
        fm, re.M)
    if not wiring:
        fail(f"{agent}: Claude agent file doesn't wire agent-shell-allowlist.sh as a Bash PreToolUse hook")
        return None
    if not re.search(r'^tools: \[.*"Bash".*\]$', fm, re.M):
        fail(f"{agent}: Claude agent file doesn't list the Bash tool (the hook would be untested)")
    return wiring.group(1)


def opencode_rules(agent):
    fm = frontmatter(OPENCODE / f"{agent}.md.tmpl")
    base = "deny"
    found = RULE.findall(fm)
    if len(found) != fm.count("- action:"):
        fail(f"{agent}: parsed {len(found)} OpenCode rules of {fm.count('- action:')}: "
             "keep each rule as action / resource (double-quoted) / effect lines")
    rules = [(action, json.loads(f'"{res}"'), effect) for action, res, effect in found]
    shell = [(r, e) for a, r, e in rules if a in ("shell", "*")]
    if not shell or shell[0] != ("*", base):
        fail(f"{agent}: OpenCode rules don't start with {base} for every shell command")
    edit = [(r, e) for a, r, e in rules if a in ("edit", "*")]
    if not edit or edit[0] != ("*", base):
        fail(f"{agent}: OpenCode rules don't start with {base} for every edit")
    return shell, edit


def glob(pattern, command):
    rx = "".join(".*" if c == "*" else "." if c == "?" else re.escape(c) for c in pattern)
    if re.fullmatch(rx, command, re.S):
        return True
    return pattern.endswith(" *") and command == pattern[:-2]


def opencode(rules, command):
    effect = None
    for pattern, e in rules:
        if glob(pattern, command):
            effect = e
    return {"allow": "A", "ask": "K"}.get(effect, "D")


def outcome(r, blocked):
    """A (exit 0, no output or an "allow" decision), K (an "ask" decision),
    D (an exit-0 "deny" decision, or blocked on purpose: exit 2 with the
    BLOCKED message), or X."""
    if r.returncode == 0 and not r.stdout.strip():
        return "A"
    if r.returncode == 0:
        try:
            out = json.loads(r.stdout)["hookSpecificOutput"]
            if out["hookEventName"] == "PreToolUse":
                return {"allow": "A", "ask": "K", "deny": "D"}[out["permissionDecision"]]
        except (ValueError, KeyError, TypeError):
            pass
    if r.returncode == 2 and blocked in r.stderr:
        return "D"
    return f"X (exit {r.returncode}, stdout {r.stdout.strip()[:80]!r}, stderr {r.stderr.strip()[:80]!r})"


def _denied(r):
    """A "deny" decision (exit 0), which the tool hook gives for .env reads."""
    try:
        return r.returncode == 0 and json.loads(r.stdout)["hookSpecificOutput"]["permissionDecision"] == "deny"
    except (ValueError, KeyError, TypeError):
        return False


def hook(mode, stdin):
    r = subprocess.run(["/bin/bash", str(HOOK), mode], input=stdin, capture_output=True, text=True)
    return outcome(r, BLOCKED)


def edit_hook(stdin):
    r = subprocess.run(["/bin/bash", str(EDIT_HOOK)], input=stdin, capture_output=True, text=True)
    return outcome(r, "BLOCKED by agent-edit-allowlist")


def edit_input(path, cwd):
    return json.dumps({"cwd": cwd, "tool_input": {"file_path": path}})


def check_edits(edit_rules, qa_edit):
    """The qa-tester's Edit|Write hook and OpenCode edit rules; returns the count."""
    fm = frontmatter(CLAUDE / "qa-tester.md.tmpl")
    if not re.search(r'^    - matcher: "Edit\|Write"\n      hooks:\n        - type: command\n'
                     r'          command: "~/\.claude/hooks/agent-edit-allowlist\.sh"$', fm, re.M):
        fail("qa-tester: Claude agent file doesn't wire agent-edit-allowlist.sh as an Edit|Write hook")
    if not re.search(r'^    - matcher: "\*"\n      hooks:\n        - type: command\n'
                     r'          command: "~/\.claude/hooks/agent-tool-allowlist\.sh"$', fm, re.M):
        fail("qa-tester: Claude agent file doesn't wire agent-tool-allowlist.sh for every tool")
    for agent in AGENTS:
        tools = re.search(r"^tools: \[(.*)\]$", frontmatter(CLAUDE / f"{agent}.md.tmpl"), re.M)
        if not tools or re.search(r'"(Edit|Write|NotebookEdit)"', tools.group(1)):
            fail(f"{agent}: Claude agent file must list its tools, without Edit/Write")
        if opencode(edit_rules[agent], "src/a.ts") != "D":
            fail(f"{agent}: OpenCode rules allow edits")

    count = 0
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp).resolve() / "proj"
        (root / "src").mkdir(parents=True)
        (root / ".git").mkdir()
        norepo = Path(tmp).resolve() / "norepo"
        norepo.mkdir()
        outside = Path(tmp).resolve() / "outside"
        outside.mkdir()
        (root / "src/link").symlink_to(outside)
        (root / "src/evil.test.ts").symlink_to(outside / "x")
        # OpenCode only: absolute paths (outside the project) are denied
        # even when test-named, but scratch files in the temp folders.
        for path, want in (("/Users/x/other/src/a.test.ts", "D"), ("/Users/x/other/.maestro/a.yaml", "D"),
                           ("/var/folders/zz/T/tmp.x/repro.mjs", "A"),
                           ("/Users/x/.zshrc", "D"), ("/tmp/qa/repro.mjs", "A"),
                           ("/private/tmp/claude-502/x/scratchpad/q.sql", "A"),
                           ("/private/var/folders/zz/T/x.ts", "A")):
            count += 1
            got = opencode(qa_edit, path)
            if got != want:
                fail(f"opencode qa-tester edit: want {want} got {got}: {path}")
        for want, rel in EDIT_CASES:
            count += 2
            got = edit_hook(edit_input(f"{root}/{rel}", str(root)))
            if got != want:
                fail(f"edit hook: want {want} got {got}: {rel}")
            got = opencode(qa_edit, rel)
            if got != want:
                fail(f"opencode qa-tester edit: want {want} got {got}: {rel}")
        # Hook only: paths outside the project (but the temp folders) and
        # case tricks are denied; traversal, symlinks and malformed input
        # block.
        for want, stdin in [
            # Outside the temp folders (the test's own dirs are in one).
            ("D", edit_input("/Users/x/other/a.test.ts", str(root))),
            ("D", edit_input("/Users/x/proj2/a.test.ts", "/Users/x/proj")),
            ("D", edit_input(f"{root}/.GIT/x.test.ts", str(root))),
            ("D", edit_input(f"{root}/.Claude/agents/x.test.md", str(root))),
            ("D", edit_input(f"{norepo}/tests/a.test.ts", str(norepo))),
            ("A", edit_input("/private/tmp/qa/repro.mjs", str(root))),
            ("A", edit_input("/var/folders/zz/T/tmp.x/repro.mjs", str(root))),
            ("A", edit_input("/tmp/qa/repro.mjs", str(root))),
            ("D", edit_input("/Users/x/.zshrc", str(root))),
            ("D", edit_input(f"{root}/../outside/a.test.ts", str(root))),
            ("D", edit_input(f"{root}/src/./a.test.ts", str(root))),
            ("D", edit_input(f"{root}//a.test.ts", str(root))),
            ("D", edit_input(f"{root}/src/link/a.test.ts", str(root))),
            # Wrong case is still inside the project (macOS), so the link blocks.
            ("D", edit_input(f"{str(root).upper()}/src/link/a.test.ts", str(root))),
            ("D", edit_input(f"{root}/src/evil.test.ts", str(root))),
            ("D", edit_input("src/a.test.ts", str(root))),
            ("D", edit_input(f"{root}/src/a.test.ts", "relative")),
            ("D", edit_input(f"{root}/src/a.ts\n/tests/x", str(root))),
            ("D", edit_input(f"{root}/tests/a.test.ts\n", str(root))),
            ("D", ""), ("D", "not json"), ("D", "{}"),
            ("D", json.dumps({"tool_input": {"file_path": f"{root}/a.test.ts"}})),
        ]:
            count += 1
            got = edit_hook(stdin)
            if got != want:
                fail(f"edit hook: want {want} got {got}: {stdin[:120]!r}")
    return count


def check_edit_subproject():
    """The edit hook from a subproject cwd (front/ of a real repo): test files
    there and in a sibling subproject are allowed, other files denied."""
    count = 0
    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp).resolve() / "repo"
        (repo / "front/src").mkdir(parents=True)
        (repo / "server").mkdir()
        subprocess.run(["git", "init", "-q", str(repo)], check=True)
        for want, path in (("A", "front/src/a.test.ts"), ("A", "server/x_test.go"), ("D", "front/src/a.ts")):
            count += 1
            got = edit_hook(edit_input(f"{repo}/{path}", f"{repo}/front"))
            if got != want:
                fail(f"edit hook from front/: want {want} got {got}: {path}")
    return count


def check_mcp():
    """The qa-tester's OpenCode MCP rules allow each server's tools, by the
    action name OpenCode gives them (<server>_<tool>, other characters as _)."""
    fm = frontmatter(OPENCODE / "qa-tester.md.tmpl")
    rules = [(a, e) for a, _, e in RULE.findall(fm) if a not in ("shell", "edit", "read")]
    servers = json.loads((ROOT / "dot_config/opencode/opencode.json").read_text())["mcp"]
    for server in QA_MCP:
        if server not in servers:
            fail(f"qa-tester: MCP server {server!r} isn't in opencode.json")
        action = re.sub(r"[^a-zA-Z0-9_-]", "_", server) + "_some_tool"
        if opencode(rules, action) != "A":
            fail(f"qa-tester: OpenCode rules don't allow MCP action {action!r}")
    # The issue tracker, inbox and database servers are allowed; every other
    # MCP server is denied, which keeps its tools out of the prompt (all of
    # them listed made it too long). execute stays denied so Code Mode is
    # off and the tools are listed directly. Built-in actions are allowed.
    for other, want in (("linear-heures_get_issue", "A"), ("resend-heures_list_emails", "A"),
                        ("linear_save_issue", "A"), ("Neon_run_sql", "A"), ("neon_run_sql", "A"),
                        ("github_create_issue", "D"), ("exa_web_search_exa", "D"),
                        ("figma_use_figma", "D"), ("expo_appstore_delete_review_response", "D"),
                        ("posthog-heures_query_run", "D"), ("netlify_deploy", "D"),
                        ("context7_query-docs", "D"), ("sequential-thinking_sequentialthinking", "D"),
                        ("generate_image", "D"),
                        ("webfetch", "A"), ("websearch", "A"), ("subagent", "A"), ("external_directory", "A"),
                        ("glob", "A"), ("grep", "A"),
                        ("execute", "D"), ("opencode_worktree_create", "D"),
                        ("opencode_session_move", "D"), ("skill", "A"), ("question", "A")):
        got = opencode(rules, other)
        if got != want:
            fail(f"qa-tester: OpenCode rules give {got} for {other!r}, want {want}")
    # .env reads: the qa-tester's only denies besides those.
    reads = [(r, e) for a, r, e in RULE.findall(fm) if a in ("read", "*")]
    for path, want in (("front/.env", "D"), (".env.local", "D"), (".env", "D"), ("front/.env.test", "D"),
                       (".env.example", "A"), ("front/.env.example", "A"), ("front/src/a.ts", "A"),
                       ("src/config.env.ts", "A")):
        got = opencode(reads, path)
        if got != want:
            fail(f"qa-tester: OpenCode read rules give {got} for {path!r}, want {want}")
    for want, tool, tool_input in TOOL_CASES:
        r = subprocess.run(["/bin/bash", str(TOOL_HOOK)], capture_output=True, text=True,
                           input=json.dumps({"tool_name": tool, "tool_input": tool_input}))
        got = outcome(r, "BLOCKED by agent-tool-allowlist")
        if got == "A" and not r.stdout.strip():
            got = "P"
        if got != want:
            fail(f"tool hook: want {want} got {got}: {tool} {tool_input}")
    for stdin in ["", "not json", "{}", '{"tool_name":42}', '{"tool_name":"Read","tool_input":{}}']:
        r = subprocess.run(["/bin/bash", str(TOOL_HOOK)], input=stdin, capture_output=True, text=True)
        if outcome(r, "BLOCKED by agent-tool-allowlist") != "D":
            fail(f"tool hook should block malformed input {stdin!r}")
    return len(QA_MCP) + 25 + 5 + len(TOOL_CASES) + 5


# The qa-tester runs on its own: A (allowed, no prompt) or D (denied), for
# its Claude Code guard hook and its OpenCode rules; "-" skips a side
# (OpenCode checks each part of a compound command on its own).
QA_GUARD = ROOT / "dot_claude/hooks/executable_agent-qa-guard.sh"
QA_CASES = [
    # The checks and tests, in every form.
    ("A", "A", "git status"),
    ("A", "A", "git diff develop...HEAD --stat"),
    ("A", "A", "yarn lint --quiet"),
    ("A", "A", "yarn tsc"),
    ("A", "A", "yarn test:run src/cart/useCart.test.ts"),
    ("A", "A", "pnpm --dir front test"),
    ("A", "A", "make -C server test -j4"),
    ("A", "A", "go test ./... -run=TestTotal -count=1"),
    ("A", "A", "maestro test .maestro/login.yaml"),
    ("A", "-", "cd front && yarn test 2>&1 | tail -40"),
    # What the heures-app QA runs needed.
    ("A", "A", "docker compose up -d --wait"),
    ("A", "A", "pnpm db:migrate"),
    ("A", "A", "DATABASE_URL=postgres://postgres:postgres@127.0.0.1:54320/heures pnpm db:seed"),
    ("A", "A", "pnpm dev > /tmp/dev.log 2>&1"),
    ("A", "A", "curl -s http://localhost:5173/api/health"),
    ("A", "A", "node /tmp/qa/repro.mjs"),
    ("A", "A", "pnpm install"),
    ("A", "A", "yarn add -D left-pad"),
    ("A", "A", "yarn test -u"),
    ("A", "A", "yarn playwright test --update-snapshots"),
    ("A", "A", "rm -rf node_modules/.cache/x"),
    ("A", "A", "rm /tmp/qa/x"),
    # git and GitHub reads, and branch checkouts.
    ("A", "A", "git checkout feature/x"),
    ("A", "A", "git switch -c qa/x origin/feature/x"),
    ("A", "A", "git fetch origin"),
    ("A", "A", "git worktree add /tmp/qa-wt feature/x"),
    ("A", "A", "git stash list"),
    ("A", "A", "git log --grep commit"),
    ("A", "A", "git branch -a"),
    ("A", "A", "gh pr checkout 524"),
    ("A", "A", "gh pr view 524 --json body -q .body"),
    ("A", "A", "gh pr diff 524"),
    ("A", "A", "gh api repos/o/r/pulls/524/files"),
    ("A", "A", "gh api graphql -f query='{ viewer { login } }'"),
    ("A", "A", "gh run view 123 --log-failed"),
    # git writes.
    ("D", "D", "git commit -m x"),
    ("D", "D", "git -C server commit -m x"),
    ("D", "D", "git push"),
    ("D", "D", "git push origin HEAD --force"),
    ("D", "D", "git reset --hard origin/develop"),
    ("D", "D", "git rebase develop"),
    ("D", "D", "git merge develop"),
    ("D", "D", "git cherry-pick abc123"),
    ("D", "D", "git apply /tmp/fix.patch"),
    ("D", "D", "git clean -fd"),
    ("D", "D", "git restore src/a.ts"),
    ("D", "D", "git checkout ."),
    ("D", "D", "git checkout -- src/a.ts"),
    ("D", "D", "git checkout HEAD -- src/a.ts"),
    ("D", "D", "git checkout -f feature/x"),
    ("D", "D", "git stash"),
    ("D", "D", "git stash pop"),
    ("D", "D", "git branch -D feature/x"),
    ("D", "D", "git branch -m new"),
    ("D", "D", "git tag v1"),
    ("D", "D", "git worktree remove /tmp/qa-wt"),
    ("D", "D", "git config --global user.email x"),
    ("D", "-", "yarn test && git push"),
    # GitHub writes.
    ("D", "D", "gh pr merge 524 --rebase"),
    ("D", "D", "gh pr comment 524 --body x"),
    ("D", "D", "gh pr review 524 --approve"),
    ("D", "D", "gh pr create --fill"),
    ("D", "D", "gh pr -R o/r merge 524"),
    ("D", "D", "gh issue create --title x"),
    ("D", "D", "gh issue close 12"),
    ("D", "D", "gh api -X PUT repos/o/r/pulls/524/merge"),
    ("D", "D", "gh api repos/o/r/issues/12/comments -f body=x"),
    ("D", "D", "gh api graphql -f query='mutation { x }'"),
    ("D", "D", "gh release create v1"),
    ("D", "D", "gh workflow run deploy.yml"),
    ("D", "D", "gh secret set TOKEN"),
    ("D", "D", "gh repo edit --visibility public"),
    # Deploys and infra.
    ("D", "D", "netlify deploy --prod"),
    ("D", "D", "vercel deploy"),
    ("D", "D", "vercel --prod"),
    ("D", "D", "wrangler deploy"),
    ("D", "D", "terraform apply -auto-approve"),
    ("D", "D", "kubectl apply -f k8s/"),
    ("D", "D", "helm upgrade app ./chart"),
    ("D", "D", "fly deploy"),
    ("D", "D", "eas submit -p ios"),
    ("D", "D", "aws s3 sync dist s3://bucket"),
    ("D", "D", "gcloud run deploy app"),
    ("D", "D", "npm publish"),
    ("D", "D", "make deploy"),
    ("A", "A", "terraform plan"),
    ("A", "A", "kubectl get pods"),
    # Rewriting sources.
    ("D", "D", "yarn lint --fix"),
    ("D", "D", "pnpm prettier --write src"),
    ("D", "D", "npx biome check --apply"),
    ("D", "D", "gofmt -w ./internal"),
    ("D", "D", "go fmt ./..."),
    ("A", "A", "yarn lint --fix-dry-run"),
    # Wiping.
    ("D", "D", "rm -rf /"),
    ("D", "D", "rm -rf ~"),
    ("D", "D", "rm -rf ~/code"),
    ("D", "D", "rm -rf .."),
    ("D", "-", "rm -rf *"),
    # From the review: deploys through package managers and runners.
    ("D", "D", "npm run deploy"),
    ("D", "D", "yarn deploy"),
    ("D", "D", "pnpm run deploy:prod"),
    ("D", "D", "yarn release"),
    ("D", "D", "npx wrangler deploy"),
    ("D", "D", "npx vercel deploy"),
    ("D", "D", "pnpm exec firebase deploy"),
    ("D", "D", "yarn cdk deploy"),
    ("D", "D", "bunx sls deploy"),
    ("A", "A", "yarn test src/deploy.test.ts"),
    ("A", "A", "yarn release-notes"),
    # git aliases and typos (help.autocorrect would run them), and read aliases.
    ("D", "D", "git pf"),
    ("D", "D", "git ci -m x"),
    ("D", "D", "git rh"),
    ("D", "D", "git cma x"),
    ("D", "D", "git comit -m x"),
    ("D", "D", "git pull"),
    ("A", "A", "git st"),
    ("A", "A", "git co feature/x"),
    ("A", "A", "git br -a"),
    ("A", "A", "git --no-pager log -5"),
    ("D", "D", "git --no-pager commit -m x"),
    ("D", "D", "git --git-dir=.git push"),
    ("D", "D", "git -C wt checkout -- ."),
    ("D", "D", "git -C wt stash"),
    ("D", "D", "git -C x branch -D y"),
    ("D", "D", "git config user.email x"),
    ("A", "A", "git config user.email"),
    ("A", "A", "git config --get user.email"),
    ("A", "A", "git config --list"),
    ("D", "D", "git config --global --get user.email"),
    # One command at a time (the hook used to match across && and ;).
    ("A", "-", "git checkout feat/x && yarn test -- src/a.test.ts"),
    ("A", "-", "git checkout x && yarn eslint ."),
    ("A", "-", "git branch --show-current && jest -c jest.config.js"),
    ("A", "-", "rm -rf dist && cd .."),
    ("D", "-", "git stash && yarn test"),
    ("D", "-", "yarn test; git push"),
    ("D", "-", "(git push)"),
    # More GitHub writes.
    ("D", "D", "gh pr update-branch 524"),
    ("D", "D", "gh pr revert 524"),
    ("D", "D", "gh pr -R o/r comment 524 --body x"),
    ("D", "D", "gh auth switch"),
    ("D", "D", "gh auth logout"),
    ("A", "A", "gh auth status"),
    # Options before the infra verb.
    ("D", "D", "kubectl --context prod apply -f x.yaml"),
    ("D", "D", "kubectl -n x delete pod y"),
    ("D", "D", "helm -n x upgrade app ./chart"),
    ("D", "D", "terraform -chdir=infra apply"),
    # Wiping the project, credentials.
    ("D", "D", "rm -rf ."),
    ("D", "D", "rm -rf ./"),
    ("A", "A", "rm -rf ./dist"),
    ("A", "A", "rm -rf .next"),
    ("D", "D", "cat ~/.ssh/config"),
    ("D", "D", "cat ~/.aws/credentials"),
    ("D", "D", "ls ~/.password-store"),
]


def check_qa():
    """The qa-tester's Claude Code guard hook and OpenCode shell rules;
    returns the count."""
    fm = frontmatter(CLAUDE / "qa-tester.md.tmpl")
    if not re.search(r'^    - matcher: "Bash"\n      hooks:\n        - type: command\n'
                     r'          command: "~/\.claude/hooks/agent-qa-guard\.sh"$', fm, re.M):
        fail("qa-tester: Claude agent file doesn't wire agent-qa-guard.sh as a Bash PreToolUse hook")
    fm = frontmatter(OPENCODE / "qa-tester.md.tmpl")
    found = RULE.findall(fm)
    if len(found) != fm.count("- action:"):
        fail(f"qa-tester: parsed {len(found)} OpenCode rules of {fm.count('- action:')}")
    if not found or found[0] != ("*", "*", "allow"):
        fail("qa-tester: OpenCode rules don't start with allow for everything")
    rules = [(json.loads(f'"{res}"'), e) for a, res, e in found if a in ("shell", "*")]
    count = 0
    for want_hook, want_oc, command in QA_CASES:
        if want_oc != "-":
            count += 1
            got = opencode(rules, command)
            if got != want_oc:
                fail(f"opencode qa-tester: want {want_oc} got {got}: {command!r}")
        if want_hook != "-":
            count += 1
            r = subprocess.run(["/bin/bash", str(QA_GUARD)], capture_output=True, text=True,
                               input=json.dumps({"tool_input": {"command": command}}))
            got = outcome(r, "BLOCKED by agent-qa-guard")
            # Allowed means an explicit allow: no decision would fall back
            # to the usual permissions, which ask.
            if got == "A" and '"allow"' not in r.stdout:
                got = "P"
            if got != want_hook:
                fail(f"qa guard hook: want {want_hook} got {got}: {command!r}")
    for stdin in ["", "not json", "{}", '{"tool_input":{"command":42}}']:
        count += 1
        r = subprocess.run(["/bin/bash", str(QA_GUARD)], input=stdin, capture_output=True, text=True)
        if outcome(r, "BLOCKED by agent-qa-guard") != "D":
            fail(f"qa guard hook should block malformed input {stdin!r}")
    return count


def main():
    modes = {a: hook_mode(a) for a in AGENTS}
    parsed = {a: opencode_rules(a) for a in AGENTS}
    rules = {a: shell for a, (shell, _) in parsed.items()}
    qa_fm = frontmatter(OPENCODE / "qa-tester.md.tmpl")
    qa_edit = [(json.loads(f'"{res}"'), e) for a, res, e in RULE.findall(qa_fm) if a in ("edit", "*")]
    count = (check_edits({a: edit for a, (_, edit) in parsed.items()}, qa_edit) + check_mcp()
             + check_qa())

    text = (Path(__file__).parent / "cases.tsv").read_bytes().decode("utf-8")
    for n, line in enumerate(text.split("\n"), 1):
        if not line.strip() or line.startswith("#"):
            continue
        try:
            who, want_hook, want_oc, command = line.split("\t", 3)
        except ValueError:
            sys.exit(f"cases.tsv:{n}: expected 4 tab-separated columns")
        for token, char in ESCAPES.items():
            command = command.replace(token, char)
        if who not in GROUPS and who not in AGENTS:
            sys.exit(f"cases.tsv:{n}: unknown agent {who!r}")
        for agent in GROUPS.get(who, [who]):
            count += 1
            if modes[agent]:
                got = hook(modes[agent], json.dumps({"tool_input": {"command": command}}))
                if got != want_hook:
                    fail(f"cases.tsv:{n} hook {agent}: want {want_hook} got {got}: {command!r}")
            if want_oc != "-":
                got = opencode(rules[agent], command)
                if got != want_oc:
                    fail(f"cases.tsv:{n} opencode {agent}: want {want_oc} got {got}: {command!r}")

    for stdin in ["", "not json", "{}", '{"tool_input":{}}', '{"tool_input":{"command":42}}',
                  '{"tool_input":{"command":""}}']:
        for mode in ("git", "security"):
            count += 1
            got = hook(mode, stdin)
            if got != "D":
                fail(f"hook ({mode}) should block malformed input {stdin!r}, got {got}")

    count += check_edit_subproject()
    for f in failures:
        print("FAIL", f)
    print(f"{count} checks, {len(failures)} failures")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
