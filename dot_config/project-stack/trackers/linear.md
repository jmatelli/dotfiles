# Linear

**Needs**: the project's Linear MCP server (named `linear…`: `linear`, `linear-heures`…).

**Candidates** (bare name, or no project named): the projects of the teams whose issues this repo's branches and PRs mention (or the workspace's teams if none), not completed, canceled or paused.

| Action | Linear |
|---|---|
| **project** | a Linear project; an issue key `ABC-123` stands for its project |
| **issue done** | a state of type completed or canceled (Done, Canceled, Duplicate…) |
| **taken** | In Progress or In Review assigned to someone else, or its `gitBranchName` on the remote outside your stack |
| **order** | blocked-by relations, milestone order, priority (Urgent first), the project's sort order |
| **project in progress** | the project status of type `started` |
| **current cycle** | the team's active cycle; a team without cycles: skip |
| **branch name** | the issue's `gitBranchName` |
| **in progress** | the state named In Progress, else the team's first state of type `started` |
| **in review** | the state named In Review |
| **PR mention** | the issue ID in the PR title (Linear's GitHub integration links the branch name too) |
| **link PR** | attach the PR URL if the integration didn't |
| **back off** | the state it had before |
| **comment** | a Linear comment |
| **follow-up** | an issue in the same project, related to this one, no cycle, label `project-stack-follow-up` (create the label if the team lacks it) |

Another repo's issue: one whose team or description points at another repo.
