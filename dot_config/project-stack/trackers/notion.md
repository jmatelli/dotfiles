# Notion

**Needs**: the Notion MCP server (named `notion…`; tools like `notion-search`, `notion-fetch`, `notion-update-page`, `notion-create-pages`, `notion-create-comment`, `notion-get-self`, `notion-get-users`). Its tool list is the source of truth: workspaces can hide some tools.

**Writes**: page properties (`notion-update-page` with property updates), new task pages (`notion-create-pages`) and comments. Rules block changing a database's schema (`notion-update-database`, `…data-source`, `notion-create-database`), moving pages (`notion-move-pages`), and, in Claude Code, `notion-update-page` with `replace_content…`; in OpenCode nothing stops that one, so never replace a page's content: a task page's body is the user's.

Notion has no fixed shape: read the databases first (`notion-fetch` on the database shows its properties and options) and map the actions to the properties that exist. The usual shape is Notion's Projects & Tasks template: a Projects database, a Tasks database with a relation to it, and optionally a Sprints database.

**Candidates** (bare name, or no project named): pages of a projects database (a database with a relation to a tasks database) not in a complete status, whose tasks mention this repo or whose workspace is the one this repo's PRs link to.

| Action | Notion |
|---|---|
| **project** | a **project page** (its related tasks), or a tasks **database** or view (its open items); an issue is a task page |
| **issue done** | its Status in the Complete group (Done, Archived…), or a Done checkbox checked |
| **taken** | its Assignee (or Owner) property is someone else and its Status in the In progress group, or a branch or open PR with its ID that isn't in your stack |
| **order** | a Blocked by / Blocking relation, Priority, Due date |
| **project in progress** | the project page's Status → In progress. No Status: skip |
| **current cycle** | the task's Sprint relation → the Sprints database's current sprint (Sprint status Current, or dates that include today). No Sprint property: skip |
| **branch name** | the task's unique ID property (`TASK-42`) → `<ID>-<title slug>`; no ID property: `<title slug>-<first 8 characters of the page ID>` |
| **in progress** | add the user to Assignee (`notion-get-self`), Status → In progress |
| **in review** | Status → In review |
| **PR mention** | the task's unique ID in the PR title, and the task's URL in the PR body |
| **link PR** | a GitHub Pull Requests or URL property if the database has one, else a comment with the PR URL |
| **back off** | its earlier Status; remove the user from Assignee only if this run added them |
| **comment** | `notion-create-comment` on the task page |
| **follow-up** | a task page in the same database, related to the project, no sprint, with `project-stack-follow-up` set in a Tags/Labels multi-select if there is one (setting a new value adds the option: leave the database itself alone), else at the start of its title |

Never move a task to a Complete status. Another repo's issue: one whose properties or text point at another repo.
