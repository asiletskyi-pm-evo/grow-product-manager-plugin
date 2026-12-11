# task-dupes-protocol.md

> Shared reference (since v4.28.0). Before a Jira task is created, the tasks that already exist are read, and each task about to be created is checked against them: one already there is named and not created, one that may be the same is a question, never a guess. The checker is `scripts/task_dupes.py` (§5). The Epic has its own check (`references/epic-chain-protocol.md` §3–§4); this file is for the tasks under it and for tasks with no Epic at all.

## 1. Who runs it

| Caller | When | What it checks |
|---|---|---|
| `task-creator` | Step 6a, after the work types are known and before the Step 6b summary | every task of the batch, by its work type and the items its trace line will name |
| `requirements-creator` mode Sync | S4, the plan's `create_task` writes (`references/change-sync-protocol.md` §6) | each new task of the sync |
| `meeting-processor`, `cjm-research`, `focus-advisor` | through `task-creator` — they never create a Jira task themselves (`skills/meeting-processor/references/chaining.md`) | an action item, a backlog item or a reminder made a task — by its summary alone |

A run that creates tasks and skips this check is a defect, whatever the number of tasks: a second run on the same page made a second set of tasks before v4.28.0.

## 2. What is read

Read before the check, never written; the query goes into the tool's JQL argument, never into a shell command (`search-protocol.md` §3a):

1. **A feature with a requirements page and an Epic** — `project = {PROJ} AND (parent = {Epic} OR labels = "{feature code}")`, every status: a closed task counts. For each task its key, summary, issue type, labels, status category and description (`fields: ["summary", "issuetype", "labels", "status", "description"]`, `references/jira-data-protocol.md`). Over 100 results → the next page, never a cut list.
2. **A task with no page** (an action item, a backlog item) — `project = {PROJ} AND summary ~ "{two to four words of its title}" AND (statusCategory != Done OR resolved >= -30d)`; the same fields. No Epic and no feature code: the check goes by the summary alone.
3. **The note** — its `change_sync.traced` (`references/change-sync-protocol.md` §7), when the feature has one: the items of a closed task that carries no trace line.

What was read goes into a JSON state file — `page {id}` (empty for a task with no page), `feature_code`, `tasks: [{key, summary, issuetype, labels, status_category, description}]` — and the batch into a draft file — `tasks: [{id, work_type, summary, items}]`, `items` the ids the trace line will name (`FR-8`, `AC-2`). A task's items are read from its trace line (`## Requirements` — `FR n, m`) and its Definition of Done's `AC-n`, never from its words. Its work type is its summary's tag (`[BE]`; a team's tag before it is skipped), else its work-type label (`skills/task-creator/references/task-format.md`), else its issue type.

## 3. Verdicts

| Verdict | What |
|---|---|
| `new` | nothing of it is there — created |
| `exists` | a task of the same work type already carries every item it names, under the same or a similar summary, or several such tasks carry them between them; or, for a task that names no item, a task of the same summary — not created, the task named with its status (a closed one: what is left to do is Sync's follow-up, `change-sync-protocol.md` §5, not a second task) |
| `partly` | a task of the same work type carries some of its items — the draft is cut to the rest (`items_left`), the preview says which task holds the others |
| `ask` | a task that may be the same one: the feature's task of the same work type with no trace, a summary of the same or a similar name (one holds the other as whole words, or most words in common), or a task carrying all its items under another summary — «чи це вона?», never a guess |
| `twice` | the same task twice in one batch (the same work type and summary) — created once |

| Result | What |
|---|---|
| `clear` | every task is `new` |
| `found` | something is already there — the summary names it; nothing to ask |
| `ask` | one task or more waits for the PM's answer — nothing is created before it |

| Finding | What |
|---|---|
| `unlabelled` | a task whose trace links this page lacks the feature's label — counted as the feature's; the preview proposes the label (the whole list sent, `integration-strategy.md` 1c) |
| `bad_answer` | an answer names a task the check did not ask about, a draft task that was not asked, or one that is not in the draft — not used |

## 4. The preview and the answers

The verdicts go into the message that already asks for the «так» (`task-creator` Step 6b, Sync's §5 preview) — no extra turn: a line «Вже є: PROJ-… [BE] … (FR 8, 9, в роботі) — не створюю» for each `exists`, «FR 3 уже в PROJ-…, створюю лише для FR 5» for each `partly`, and one question for each `ask` with its candidates as links. The PM names a task (→ `exists`) or says it is new (→ `new`); the answers go back as `--answers` (a JSON object, draft id → issue key or `"new"`) and the check runs again — the creates are the result's `create` list and nothing else. An `exists` the PM wants created anyway is their word in that message, kept in the Step 11 report.

A task the run did not create because it exists is listed in the report with its key, so the report shows the whole feature, not only what was made.

## 5. The script

| Command | What |
|---|---|
| `check --state FILE --draft FILE [--note NOTE] [--answers FILE]` | §3: each draft task's verdict with the tasks that match it and why (`trace`, `trace_other_name`, `same_name`, `similar_name`, `untraced`), `items_left` for `partly`, the counts, the findings, and `create` — the draft ids to create |
| `schema` | the results, verdicts, findings and commands this file must agree with (`validate-consistency.sh` check 37) |

Every command ends with one `DUPES_RESULT {json}` line; exit 2 for an argument, a file, a state, a draft or a note that does not read. It writes nothing. Stdlib only. Tests: `testing/task_dupes_test.py` on the fictional Zorg feature (`testing/fixtures/change-sync/`).

## 6. What never happens

- A task created before this check, or while an `ask` waits for its answer.
- A task matched by its words alone made `exists` — a summary of the same name makes `exists` only with the same work type and no trace that says otherwise; a similar one is always a question.
- A task re-created to fix it: a wrong field, title or description is edited on the task that exists (`task-creator` Step 13); a new task in its place only on the PM's word, with the old one named in the same preview.
- A closed task re-opened or edited to avoid a new one — the change it needs is Sync's follow-up.
