# Jira

**Needs**: the Atlassian Rovo MCP server (named `atlassian…` or `jira…`), or an authenticated Jira CLI: `jira` (jira-cli: `jira me`) or `acli jira` (`acli jira auth status`). The Rovo server advertises a few primary tools and finds the rest on demand: search its tools for transitions, comments and issue edits rather than assuming their names (`searchJiraIssuesUsingJql`, `getJiraIssue`, `getTransitionsForJiraIssue`, `transitionJiraIssue`, `editJiraIssue`, `addCommentToJiraIssue`, `createJiraIssue`, `lookupJiraAccountId`…).

**Candidates** (bare name, or no project named): in the Jira projects whose keys appear in this repo's branches, commits and PR titles, the epics not done (JQL `issuetype = Epic AND statusCategory != Done`), then unreleased versions. A whole Jira project is too broad to be one: offer its epics instead.

| Action | Jira |
|---|---|
| **project** | an **epic** (its child issues: JQL `parent = <KEY>`, and their sub-tasks: `parent in (<child keys>)`), an unreleased **version** (`fixVersion = "<name>"`), a **component**, or a **label**. An issue key `ABC-123`: an epic is the project; another issue stands for its epic (walk up `parent`: a sub-task's parent is a story); no epic: a one-issue work list |
| **issue done** | status category Done |
| **taken** | assigned to someone else with status category In Progress, or a branch or PR with its key that isn't in your stack (the issue's development panel, or the remote's branches) |
| **order** | "is blocked by" links, rank (board order), priority (Highest first), due date |
| **project in progress** | an epic: the **transition** to In Progress. A version, component or label: skip |
| **current cycle** | the active sprint of the board the project's issues are on (JQL `sprint in openSprints()` shows it; several boards with open sprints: the one most of the issues are on, else skip and note): set the issues' Sprint field to it (`editJiraIssue` on the Sprint custom field, `customfield_10020` on most Cloud sites, with the sprint ID; or `jira sprint add <sprint-id> <keys…>`). No Jira Software board, no active sprint, or no tool that can set it: skip |
| **branch name** | `<KEY-123>-<title slug>`: Jira's development integration links branches, commits and PRs that contain the key |
| **in progress** | assign the user (their account ID from `atlassianUserInfo`, `lookupJiraAccountId` or `jira me`), then the **transition** to In Progress |
| **in review** | the **transition** to In Review or Code Review |
| **PR mention** | the issue key at the start of the PR title |
| **link PR** | if the development panel doesn't show it, a remote link or a comment with the PR URL |
| **back off** | the **transition** to its earlier status (none: leave it, note it); unassign only if this run assigned them |
| **comment** | `addCommentToJiraIssue` / `jira issue comment add` |
| **follow-up** | an issue in the same Jira project and epic, label `project-stack-follow-up`, no sprint, linked "relates to" this one |

A **transition** to a status is picked by where it goes, not by its own name (Jira's stock transition into In Progress is called Start Progress): from `getTransitionsForJiraIssue` (or `jira issue move` / `acli`), the one whose target status (`to.name`) is that status, ignoring case; for In Progress only, else the one whose target's status category is In Progress and whose name isn't a review status. Never a transition whose target's status category is Done (`to.statusCategory.key` `done`). None fits: leave the issue as it is and note it.

Another repo's issue: one whose component or description points at another repo. Use the Atlassian server for Jira only: its Confluence tools that create or update pages are blocked.
