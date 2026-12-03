# GitHub issues

**Needs**: `gh` with the `project` scope (`gh auth status`; boards and the issues' `projectItems` can't be read without it): otherwise ask the user to run `gh auth refresh -s project`.

**Tools**: `gh issue` (`view --json` has `parent`, `subIssues`, `blockedBy`, `blocking`, `issueType`, `projectItems`, `closedByPullRequestsReferences`), `gh project` for boards, `gh label`, and `gh api graphql -f query='…'` for reads only (the current iteration, milestones), with values written into the query (no `$variables`, `@file` or `--input`); your login is `{ viewer { login } }`. Rules block GraphQL mutations, the GitHub MCP server, and `gh issue develop` except `--list`.

**Candidates** (bare name, or no project named): this repo's open issues with open sub-issues (by title), the repo owner's boards linked to the repo (`gh project list --owner <owner>`), the repo's open milestones, and its labels (bare name only). Without the `project` scope, leave boards out and say so.

| Action | GitHub |
|---|---|
| **project** | a **parent issue** (`#<n>`, its sub-issues, recursively; without sub-issues, a one-issue work list), a **board** (`github.com/orgs/<org>/projects/<n>` or `/users/<user>/projects/<n>`: its open issues), a **milestone**, or a **label** (`label:<name>`) |
| **issue done** | closed |
| **taken** | assigned to someone else, or with someone else's branch or open PR: a linked branch (`gh issue develop --list <n>`), or a PR (`gh pr list --state open --json number,headRefName,author,body`) whose head branch starts with `<n>-` or whose body names `#<n>` |
| **order** | `blockedBy`, sub-issue order, milestone due date, a Priority board field or `priority`/`urgent`-style labels, issue number |
| **project in progress** | parent issue: its board item's Status → In Progress (no board: skip). A board, a milestone or a label have no status: skip |
| **current cycle** | the **board**'s iteration field: add work-list issues missing from it (`gh project item-add`), set the field to the current iteration (`startDate` ≤ today < `startDate` + `duration`). No board, no iteration field, or no current iteration: skip |
| **branch name** | `<n>-<title slug>` (no branch name of its own) |
| **in progress** | assign the user (`gh issue edit <n> --add-assignee @me`); on a **board**, Status → In Progress |
| **in review** | on a **board**, Status → In Review |
| **PR mention** | `Closes #<n>` in the PR body |
| **link PR** | comment on the issue with the PR URL |
| **back off** | restore the board Status; unassign only if this run assigned them |
| **comment** | `gh issue comment <n> --body-file …` |
| **follow-up** | an issue in this repo whose body starts "Follow-up of #<n>", label `project-stack-follow-up`, in the same milestone or board (no iteration); never a sub-issue of the parent, never with the project's own label |

The **board** is the one the user named; for a parent issue, the board its item is on in the repo owner's account (several: the one with an iteration field, else the first, and note it). Its iteration field is the one named Iteration or Sprint, else the only one (several and none named so: skip the cycle, note it). Fields, options, iterations and item IDs come from `gh project field-list`, `gh project item-list` and `gh api graphql`; set them with `gh project item-edit`.

Another repo's issue: sub-issues, blockers and board items whose repository isn't this one. `Closes #<n>` would close this repo's issue `<n>` instead.

**Caveat for the final report**: `Closes #<n>` closes the issue only when the PR merges into the default branch; when the trunk isn't the default branch, the issues stay open.
