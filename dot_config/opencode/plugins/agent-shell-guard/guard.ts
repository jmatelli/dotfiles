// The check itself, kept free of OpenCode imports so
// tests/agent-allowlist/run.py can load it with plain node.
//
// The read-only agents' rules deny anything zsh would expand into something
// else (quotes, $, braces…), so what the rules see is what runs. Some of it
// can't be a rule, so it's here:
//
// - Backslashes. OpenCode turns every \ into / in both the command and the
//   pattern before matching, so a "*\*" rule becomes "*/*" and denies every
//   path. Unchecked, `git diff -\-output=x` runs as --output=x yet never
//   matches "*--output*".
// - Globs (* ? [). A * in a pattern is always a wildcard, and can't be
//   escaped. zsh expands `git diff HEAD *` to the file names, and a reviewed
//   repo can hold a file named --output=package.json.
// - Paths outside the repo: an argument (or a --flag= value) starting with /
//   or ~, or with a .. component, and --no-index. Given a path outside the
//   repo, git diff compares plain files, so `git diff /dev/null ~/.ssh/key`
//   would print the key. /dev/null alone is allowed, for trivy's fixed
//   --config /dev/null. Paths inside the repo are written relative.

export const AGENTS: readonly string[] = [
  "code-reviewer",
  "deep-reviewer",
  "performance-optimizer",
  "security-auditor",
]

function outside(word: string): boolean {
  if (word === "--no-index") return true
  return word.split("=").some(
    (part) =>
      (part.startsWith("/") && part !== "/dev/null") ||
      part.startsWith("~") ||
      part.split(/[/:]/).includes(".."),
  )
}

// The reason to deny, or undefined to leave the decision alone. An unknown
// agent counts as guarded: a command is refused rather than let through on a
// lookup failure.
export function blocked(agent: string | undefined, action: string, resources: readonly string[]): string | undefined {
  if (action !== "shell") return undefined
  if (agent !== undefined && !AGENTS.includes(agent)) return undefined
  for (const command of resources) {
    if (command.includes("\\")) return "No backslashes in shell commands for this agent: write each argument plainly."
    if (/[*?[]/.test(command)) return "No glob characters (* ? [) in shell commands for this agent: name the paths."
    if (command.split(/\s+/).some(outside))
      return "Paths must stay inside the repo (no /…, ~…, .. or --no-index): use repo-relative paths, and the read tool for files."
  }
  return undefined
}
