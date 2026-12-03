# Trello

**Needs**: a Trello MCP server (named `trello…`: Atlassian's at `mcp.trello.com`, or a community one). Trello has no official CLI.

**Candidates** (bare name, or no project named): the user's open boards whose name or cards mention this repo, and their lists and labels (bare name only). A card URL (`trello.com/c/…`) stands for its list.

Trello calls archiving "closing": rules block tools named archive or close, and never set a card's or list's `closed` to true.

| Action | Trello |
|---|---|
| **project** | a **board** (its open cards), a **list** on a board, or a **label** on a board; an issue is a card |
| **issue done** | in a list named like Done / Shipped / Complete, archived, or its due date marked complete |
| **taken** | another member on it while it's in an In progress / Doing list, or a branch or open PR named after it that isn't in your stack |
| **order** | blockers named in its description or checklist, then list order (left to right) and card position, then due date |
| **project in progress** | none: skip |
| **current cycle** | none: skip |
| **branch name** | `card-<idShort>-<title slug>` (the card's number on its board; the `card-` prefix keeps it apart from GitHub issue numbers) |
| **in progress** | add the user (the token's member, `me`) as a member, move it to the list named In progress or Doing (none: leave it, note it) |
| **in review** | move it to the list named In review, Review or Code review |
| **PR mention** | `card <idShort>` in the PR title (never `#<idShort>`: on GitHub that links issue `<idShort>`), the card URL in the PR body |
| **link PR** | attach the PR URL to the card |
| **back off** | move it back to its earlier list; remove the user only if this run added them |
| **comment** | a card comment |
| **follow-up** | a card in the board's backlog-like list (Backlog, To do, the first list), label `project-stack-follow-up` |

Never move a card to a done list, archive it or mark it complete. Another repo's issue: one whose description points at another repo.
