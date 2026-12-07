# epic-chain-protocol.md

> Shared reference (since v4.19.0). The epic chain: from a description of an epic to an Epic in Jira and its page in Confluence by the `planning-core.md` §2 convention, linked both ways and labelled — in one preview and one «так», and a second run that updates instead of duplicating. Who does what is §1; the planner is `scripts/epic_chain.py` (§10).
>
> **Rule of the file:** nothing is written before the PM's «так» on the one preview of §5; nothing is guessed — two candidates for one epic stop the run with a question (§4); the page holds the content and the Epic holds a short summary and the link, so the two never carry two copies to drift apart.

## 1. Who does what

| Step | Skill | What it does |
|---|---|---|
| Describe the epic | `write-concept` subtype `epic` | the content (§2), shown in chat; never writes to Jira or Confluence itself — the publication of an epic is this chain |
| Find what exists, write, link | `roadmap-architect` `onboard` (Step 4b) | §3–§7: the state, the one preview, the writes in order, the record in the note |
| Features of the epic | `requirements-creator` | a feature page `{PROJ}-{epic}.{n} - …` that links the epic's page |
| Tasks of a feature | `task-creator` | finds the Epic (its Step 2); an Epic that does not exist goes back to `onboard`, never created there |
| A multi-stage epic | `roadmap-architect` `story-map` | the map of the epic's slices (`story-map-protocol.md`) |

One phrase («опиши епік … і заведи в Jira», "describe the epic … and create it in Jira") runs `write-concept` → `onboard` in one conversation. «Заведи епік» for content already written (a page, a note) starts at `onboard`.

## 2. The epic's description

`write-concept` with `subtype: epic` resolves the template `artifact_type: epic` (`template-protocol.md`; built-in `templates/built-in/epic/default-v1.md`, a team's own `epic` template first): problem, goal, business value, success metrics, scope in and out, features (codes only when they exist — never invented), milestones without dates the PM did not give, stakeholders by role, risks and dependencies, links. The pre-mortem (`judgment-points.md` §7) goes in after the risks for a new epic whose request carries a goal or an outcome; evidence labels and the judgment footer as on any Product-contour artifact. The description is shown in chat and saved as the vault note (`type: concept`, `subtype: epic`) — the note of §7.

## 3. Find what exists

Before the preview, read — never write:

1. The note's field `epic_chain` (§7), when the note has one: the recorded Epic and page are fetched by key and id.
2. Jira — `searchJiraIssuesUsingJql`: `project = <PROJ> AND issuetype = Epic AND summary ~ "<name>"` (the name goes into the tool's JQL argument, never into a shell command), plus the remote links of each hit — the read operation `discover` returns for «remote issue links», through `executeRead` (not yet measured on v2). When the links cannot be read, a link this chain recorded (§7, the Epic and the page both in the note) counts as written; any other is planned, and the preview says the links were not read.
3. Confluence — `searchConfluence`: `type = page AND (title ~ "<name>" OR label = "epic")` in the product's space; for each hit its title, labels, version, URL and whether its body names the Epic's key.
4. A page whose title by the convention names a key (`Epic - PROJ-1234 - …`): that issue too, by key.

**One name, the team's way** (since v4.26.1, measured on a real Jira 2026-12-07). A name is matched apart from a team's tag in brackets before a summary («[TEAM] Zorg payments» is «Zorg payments») and apart from area segments before it in a title («Epic - PROJ-1 - Checkout - Zorg payments»: the name after «Checkout - » is the epic's name). A page title already by the convention keeps its area segments: the run never renames it to drop them. Before v4.26.1 the comparison was exact, and an existing pair with a team's tag planned a second Epic and a second page.

What was read goes into one JSON state file — `project`, `name`, `quarter` (`q{N}-{year}`), `goal` (the parent's key from the goal map, `planning-core.md` §4, else empty), `jira: [{key, summary, issuetype, labels, links}]`, `pages: [{id, title, url, labels, version, jira_keys}]`, and `confirmed_new: true` only after the PM's answer to `similar_name` — and to `epic_chain.py plan --state <file> --note <note> --draft <draft file>`. Read text never goes on a command line (`search-protocol.md` §3a).

## 4. States

| State | What |
|---|---|
| `none` | neither the Epic nor the page exists: create both, then link |
| `jira_only` | the Epic exists: the page is created with its key; the Epic gets only a missing label and the link |
| `page_only` | the page exists: the Epic is created; the page is renamed to the convention with the new key and linked (one new version) |
| `unlinked` | both exist: only the missing link, labels and the key on the page |
| `linked` | both exist and are linked: a new version of the page only when the description changed (§7), else nothing |
| `ambiguous` | two Epics or two pages fit, a recorded one is gone, or only an Epic or a page of a similar name exists: nothing is written; the candidates are shown and the PM names one |

| Finding | What |
|---|---|
| `ambiguous_jira` | more than one Epic of this name — which one |
| `ambiguous_page` | more than one page for this epic, or a page of its name that names another Epic — which one |
| `recorded_gone` | the note's recorded Epic or page was not found — fetched wrong, moved or deleted; never a second one silently |
| `not_epic` | an issue of this name that is not an Epic (a Story, a Task) — never taken as the Epic |
| `name_drift` | the Epic's summary or the page's name differs from the description's name — shown; the PM keeps or aligns. A page already by the convention with the right key is never renamed by the plan for a drift (since v4.26.1): an alignment is the PM's word, then a new run with that name |
| `page_edited` | the page has a version newer than the one recorded — someone edited it; its new version is held (§7) |
| `off_convention` | the page's title is not `Epic - {PROJ}-{n} - {name}`, or names another key — the rename is in the preview |
| `other_project` | the Epic is in another Jira project than the product's |
| `no_quarter` | no quarter label for the epic — asked in the preview, never invented |
| `bad_quarter` | a quarter that is not `q{N}-{year}` — not sent |
| `no_goal` | the goal map has no goal for the epic — a marking gap (`planning-core.md` §2), not a reason to invent one |
| `bad_goal` | a goal that is not an issue key — not sent as the parent |
| `similar_name` | no Epic or page of this name, but one whose name holds it or is held by it as whole words («Zorg payments» and «Zorg payments for sellers») — the run stops with the question «чи це він?» (since v4.26.1). The PM names one: the run goes on with that one's name, or with its key recorded (`record --key`). The PM says it is a new epic: the state gets `"confirmed_new": true` and the run plans the creation, the similar names still shown in the preview |

## 5. One preview, one «так»

One message, before any write: the description (or a pointer to it in chat above), the state, every write of the plan in order with what it sends, the findings as proposals, who can open the page in that space (`native-surfaces.md` §3 — the publication question), and the write checklist (`artifact-style-gate.md` → Host write gate). The PM's «так» covers every write in it; an edit in the preview re-plans before writing. `ambiguous` has no preview — first the question of §4. An automated or headless run never writes; it returns the plan.

## 6. Writes

In the plan's order — the Epic first, because its key goes into the page's title and body:

| Operation | v2 call | What it sends |
|---|---|---|
| `create_epic` | `createJiraIssue` | `projectKey`, `summary`, `issueType: "Epic"`, `labels: [quarter]`, `parent` (the goal) when set; `description` — two or three lines of summary and the page's link once it exists (an `editJiraIssue` after the page) |
| `edit_epic_labels` | `editJiraIssue` | `labels` — the whole list (the current ones plus the quarter; `integration-strategy.md` 1c point 6) |
| `create_page` | `createConfluenceContent` | `contentType: "page"`, the title with the Epic's key, the description as its body with a «Jira: PROJ-1234» line, `parent: {spaceId}` |
| `update_page` | `updateConfluenceContent` | a fresh `snapshotToken`; by its reasons — `title` (the convention), `link` (the Jira line), `content` (the new description); `versionMessage` names them |
| `add_page_labels` | `executeWrite` `addLabelsToConfluenceContent` | only the missing of `epic`, `q{N}-{year}` — it adds, never replaces |
| `link_issue_to_page` | `executeWrite` `createJiraIssueRemoteIssueLink` | `issueIdOrKey`, the page's `url`, the page's title |

`$epic_key` and `$page_id` in a plan are filled from the answers of the writes before them. A create the tool rejects returns `allowedValues` and a `repairHint` — the field is corrected and the create retried once (`integration-strategy.md` 1c); a create that answered with a key is never repeated. **A chain broken halfway** (the Epic created, the page refused): what was written is recorded at once (§7, `record` with the key alone), the PM is told what is left, and the next run plans only that — the state is `jira_only`, never `none`.

## 7. The second run

After the writes, `epic_chain.py record --note <note> --key <key> --page-id <id> --version <n> --draft <draft file>` puts one field into the note; every other byte stays.

| Field | What |
|---|---|
| `epic_key` | the Epic's key |
| `confluence_page_id` | the page's id |
| `page_version` | the page's version after this run's write |
| `draft_sha` | the fingerprint of the description written (line ends, trailing spaces and blank edges do not count) |
| `recorded` | the day of the record |

The next run finds the Epic and the page by these, never by name. The same fingerprint → no new version of the page. Another → `update_page` with `content`, asked in the preview like any write. A page whose version is newer than `page_version` → `page_edited`: the preview says that the page was edited since, and the update is held — «оновити все одно», «лише посилання й мітки» or «ні»; the default is not to overwrite a person's edit. A record without a new description (`--keep-sha`) keeps the fingerprint. With the vault off there is no note and no record: the next run finds the Epic and the page by name (§3) — still never a second one, as long as their names were not changed by hand; the preview says the run had no record.

## 8. Without a connector

No Jira or no Confluence in the session (Step 0-host, MCP): the description is still the note and a file; the preview becomes a list of what to do by hand — the Epic's fields, the page's title and labels, the two links — and nothing is reported as written. One line at the start says which connector is missing.

## 9. What comes next

The end of the run names one next step in a line, never a question list: features → `requirements-creator` (with the epic's page as the source), the tasks of a ready feature → `task-creator`, a multi-stage epic → `roadmap-architect` `story-map`, the epic's place in a quarter → `quarterly-planning`.

## 10. The script

| Command | What |
|---|---|
| `plan --state FILE [--note NOTE] [--draft FILE]` | the state, the writes in order, the Epic's labels as the whole list, the findings (§4, §6) |
| `record --note NOTE --key KEY [--page-id ID --version N] [--draft FILE \| --keep-sha]` | the field `epic_chain` of §7 — written through `publications.write_field`, every other byte kept |
| `schema` | the states, operations, findings, fields and commands this file must agree with (`validate-consistency.sh` check 33) |

Every command ends with one `EPIC_RESULT {json}` line; exit 2 for a state, a note or an argument that does not read, 1 when the note cannot be written. Stdlib only. Tests: `testing/epic_chain_test.py` on the fictional Zorg fixtures (`testing/fixtures/epic-chain/`).

## 11. What never happens

- A second Epic or a second page for one epic — an existing one is found first (§3), a doubt is a question (§4).
- A write before the «так» of §5, or a write the preview did not show.
- The Epic's description as a second full copy of the page.
- A quarter, a goal or a feature code invented to fill a gap.
- A person's edit of the page overwritten without the PM's word (§7).
