# distill-protocol.md — a wiki of your sources (since v4.17.0)

The **Distill** mode of `knowledge-library` turns a set of sources into a wiki in the user's vault. A source can be a Confluence space or a page tree, a Drive folder, a folder of notes or the uploaded files. The wiki has one note per entity: a metric, a team, a module, a decision, a term. Every claim keeps its source and day. A disagreement is kept as a `CONFLICT:` line, never decided. A question nothing answered stays a line. An index says where to start.

Search (`search-protocol.md`) answers a question from the living context at the moment it is asked. Distill reads a fixed set of sources once, so that later questions start from a page that already holds the answer with its sources.

The pipeline has four stages: extract, resolve, analyse, organise. Our extractors read the sources and the main agent folds what they return. The deterministic script `ctx vault wiki` is the only writer. Everything runs in the session on the user's own files and connectors. No step sends a source to an outside service (`data-policy.md`).

## 1. Scope — one question

Before reading anything, ask one question (`AskUserQuestion` where the host has it) that names:

- **The corpus:** what is read and roughly how many items. Over 200 items → offer a narrower scope: a sub-tree, a period, a label.
- **The folder:** a folder inside the plugin folder, by default `Wiki/<name>`. It must not be `_System/` or `Templates/`.
- **The name of the wiki.**
- **The kinds to keep:** `metric`, `team`, `module`, `mission`, `project`, `feature`, `epic`, `decision`, `term`, `concept`, `process`, `product`, `other`.

People never become pages: a person stays in the People contour (`people-context-protocol.md`). A 1-1, a review or a note marked `sensitive` is left out of the corpus and counted as left out.

## 2. Extract — the fan-out

Read the corpus with `grow-product-manager:extractor` subagents in batches (`subagent-delegation.md`; the row is in its fan-out table). Without SUBAGENT, use sequential passes with a role reset between them. The schema each batch returns, one row per item:

```
{ item, source: "<link|key|path>", title, as_of: "<YYYY-MM-DD the item states or was last updated>",
  entities: [{ name, kind, aliases }],
  facts: [{ entity, attribute, value, period, basis, quote_verbatim }],
  claims: [{ entity, text }],
  links: [{ from, to }],
  questions: [{ entity, text }] }
```

The batch's `read` and `unreadable` lists are reconciled against what was sent (`subagent-delegation.md` step 4). An item read by no batch is retried once in a batch of its own. If it is still unread, it is reported as not read. It is never counted as «nothing found».

A fact is a number with its period and its **basis**, meaning what it is counted on. A value with no stated basis keeps `basis` empty: never guess one.

## 3. Resolve — one entity, one key

The main agent folds the rows of every batch, as follows.

- **One entity, one key.**
  - Two names are the same entity only when an alias, a link, or `ctx entity` (`context-protocol.md` §5h) says so.
  - A guess is not enough.
  - Each entity gets one `key` (Latin letters, digits, `.`, `_`, `-`) and one `title`.
  - An entity the user's context already has a card for links to that card. The fact stays on the card and is not repeated in the wiki.
- **The facts of an entity are kept as they came.**
  - Two values of one attribute, period and basis are a conflict, not a choice. `ctx vault wiki` writes the `CONFLICT:` line itself.
  - A later value replaces an earlier one only when the source says so, for example «оновлено», «замість» or a new version of the same page. Then the old value gets `valid_to` in the rows (`vault-schema.md` → Knowledge marks).
- **A question is kept when no item of the corpus answers it.**
  - Mark it `unresolvable` only when every source that could hold the answer was read. List those sources in `searched`.

## 4. Analyse — what holds now

For every entity whose note would run long (many claims, or `ctx vault wiki` says it is over 8000 characters), write `picture`: 3–7 lines on what holds now, each fact with its source. Without `picture`, the script opens a long note with the entity's current facts, its conflicts and its first claims.

The ranking of «З чого почати» is the script's: the entities most linked to come first. Do not reorder it by judgement.

## 5. Organise — one writer

Write the folded rows to one file of schema `wiki-rows/1`. Put it in the session's scratch folder, never in the vault.

```json
{ "schema": "wiki-rows/1", "name": "<wiki name>", "folder": "Wiki/<name>",
  "sources": [{ "id": "S1", "title": "…", "ref": "<link|key|path>", "as_of": "YYYY-MM-DD" }],
  "read": { "planned": 40, "read": 38, "not_read": ["<item> — <reason>"] },
  "entities": [{ "key": "…", "title": "…", "kind": "metric", "aliases": [],
                 "facts": [{ "attribute": "actual", "value": "…", "period": "…", "basis": "…", "source": "S1", "as_of": "…",
                             "valid_from": "", "valid_to": "" }],
                 "claims": [{ "text": "…", "source": "S1", "as_of": "…" }],
                 "links": ["<other key>"], "picture": ["…"] }],
  "questions": [{ "text": "…", "entity": "<key>", "searched": ["S1"], "unresolvable": false }] }
```

Then, with SHELL:

1. Run `python3 "<plugin root>/scripts/ctx.py" vault wiki --rows <file>`. It reads only and shows:
   - every note it would create (`+`) or update (`~`);
   - what it skips and why;
   - the counts of entities, sources, conflicts and questions;
   - `код звіту`.

   Exit 3 means the rows did not pass. Show the reasons, fix the rows, then run it again.
2. Show the report and ask one question: «Записати вікі «<name>» у <folder>: N нотаток?» Wait for the user's «так» in this conversation.
3. On «так», run `… vault wiki --rows <file> --apply --code <code>`.
   - A changed report refuses the write. Show the new report and ask again.
   - The write takes a snapshot of every file it changes and writes one journal line. `ctx undo` takes it all back.
4. Close with the `_index.md` path, the conflicts and the open questions it holds, the «Прочитано N з M» line, and `Скасувати: ctx undo`.

**What the writer guarantees** (`scripts/ctx_wiki.py`):

- **One region per note.** The generated text of a note lives in the region `ctx:wiki`.
  - A rerun rewrites the region and keeps the user's text outside it.
  - A note of the user's own with the same name (no `ctx:wiki` region) is never touched. It is listed as skipped.
- **Facts.** Every fact and claim ends with `[<source>|<as of>]`.
  - An attribute with one value goes into the frontmatter (`<field>`, `_period`, `_basis`, `_updated`), so `ctx entity` and `ctx audit` read it.
  - An attribute with conflicting values stays in the body only.
- **Paths stay inside the folder.** A path is built from a title through `file_name()`: no separators, no leading dots. A folder outside the plugin folder, a person, or a source or link that the rows do not list refuses the whole file. Nothing is written.

Without SHELL, there is no writer. Give the wiki as one document in the chat (a live document where the host has DOCS, `native-surfaces.md` §1). It keeps the same sections and marks. Say in one line that the vault is not written without a shell.

## 6. Afterwards

- `ctx audit` reads the wiki like any note of the user's layer:
  - its open `CONFLICT:` lines (`conflict`);
  - its long notes without a picture (`picture`);
  - its open questions (information).
- `ctx search` finds its sections and marks the ones with a conflict `суперечність`.
- Refresh it by running Distill again over the same folder. Unchanged notes are «без змін», changed ones are updates.
- Each item read is still cited by its own source in every claim. The wiki is a map to the sources, never a source of its own.
