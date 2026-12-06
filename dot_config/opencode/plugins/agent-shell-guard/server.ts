// Refuses, for the read-only agents (code-reviewer, deep-reviewer,
// performance-optimizer, security-auditor), the shell commands their
// permission rules can't: backslashes, globs and paths outside the repo (see
// guard.ts). Same job as those checks in
// dot_claude/hooks/agent-shell-allowlist.sh.
//
// If this plugin doesn't load, nothing replaces it: after an OpenCode upgrade,
// have a code-reviewer run `git log -1 -\-oneline` and check it's refused
// with this plugin's message.
//
// The evaluate hook runs after the rules, on allow and ask decisions (a
// configured deny is final and never reaches it), and turns them into deny.
import { Plugin } from "@opencode/plugin"
import { blocked } from "./guard.ts"

// API results come bare or wrapped in { data }, depending on the call.
const unwrap = (value: unknown) => ((value as { data?: unknown } | undefined)?.data ?? value) as any

export default Plugin.define({
  id: "dotfiles.agent-shell-guard",
  async setup(ctx) {
    const hook = await ctx.permission.hook("evaluate", async (event) => {
      // Nothing to refuse even for a guarded agent: skip the lookup.
      if (blocked(undefined, event.action, event.resources) === undefined) return
      let agent = event.agent
      if (agent === undefined) {
        try {
          agent = unwrap(await ctx.session.get({ sessionID: event.sessionID }))?.agent ?? undefined
        } catch {} // unknown: guarded
      }
      const reason = blocked(agent, event.action, event.resources)
      if (reason === undefined) return
      event.effect = "deny"
      event.message = reason
    })
    return () => void hook.dispose()
  },
})
