# Integration Strategy

This document defines how every skill in the Grow Product Manager plugin connects to external products and services. Follow this three-step fallback chain **every time** a skill needs to interact with an external tool.

> **Host capabilities**: which of the three steps below exist at all depends on the host — see `host-profiles.md` (capability **MCP**, and Step 0-host for how to observe it). Tool namespaces in particular are host-specific: a namespace named here is an observation from one host, never a contract.
>
> **Data confidentiality**: Before gathering any data, also read and follow `data-policy.md`. Confidential data (Tableau, internal analytics, research materials, trade secrets) must NOT be passed to external LLMs or third-party services. This restriction applies regardless of which integration method is used.

---

## Fallback Chain

> **Tier-0 (design work only):** for hi-fi design / screen-generation, `design-bridge` first checks the user's declared external design toolkits (`design_toolkits[]` in `local-context.md`) per `design-toolkit-protocol.md`. A matching toolkit is used before the MCP→Registry→Browser chain below. If none matches, continue with Step 1. This tier applies only to design delegation, not to general product integrations.

### Step 1: Use existing MCP connector

Check if an MCP connector for the target product is already available in the current session. Two sources, in this order:

**1a. Declared connectors (`.mcp.json`).** The plugin declares the connectors it relies on. The host matches each entry to the user's connections — by URL for remote servers, by name for entries with an empty `url` (first-party connectors whose endpoint is dynamic) — and lists them in the plugin's **Connectors** tab with a connected / not-connected state. Their tools appear in the session under the *connector's* namespace, not the plugin's:

The namespace is **host-dependent**: the same declared server gets a different prefix on a different host, so the namespace columns are one observation per host, not a contract — the source of truth is **1b (pattern detection)**, which matches on the tool name. Codex column from the v3.0.0 pilot: the **CLI** does not match a connector by name — an entry with an empty `url` is opened as an HTTP transport and fails with `relative URL without a base` at every session start, so those four are dead in the CLI and only pattern detection (1b) can find an equivalent; the Codex **desktop app** matches by name and shows them as connected. The four empty-`url` entries are **kept on purpose**: name matching is how Claude's Connectors tab links first-party connectors, and dropping them would remove that; if Codex adopts the same convention they start working there without a plugin change. The remote entries stay TBD until a Codex session with an authorized connector is measured.

| `.mcp.json` key | Connector (host directory name) | Namespace — Claude / Cowork | Namespace — Codex CLI | Ping (auth + access) |
|---|---|---|---|---|
| `atlassian` | Atlassian MCP (v2) | `mcp__Atlassian_MCP__*` (measured, Cowork 2026-11-25) | TBD — verify in stage 3 | `getAccessibleAtlassianResources` (1c) |
| `figma` | Figma | `mcp__Figma__*` | TBD — verify in stage 3 | `whoami` |
| `gmail` | Gmail | `mcp__Gmail__*` | CLI: not usable, empty `url` fails at session start; app: connected by name (pilot, v3.0.0) | `list_labels` |
| `google calendar` | Google Calendar | `mcp__Google_Calendar__*` | CLI: not usable, empty `url` fails at session start; app: connected by name (pilot, v3.0.0) | `list_calendars` |
| `google drive` | Google Drive | `mcp__Google_Drive__*` | CLI: not usable, empty `url` fails at session start; app: connected by name (pilot, v3.0.0) | `list_recent_files` |
| `fireflies` | Fireflies | `mcp__Fireflies__*` | CLI: not usable, empty `url` fails at session start; app: connected by name (pilot, v3.0.0) | `fireflies_get_user` |
| `lazyweb` | Lazyweb | `mcp__lazyweb__*` (measured, Cowork 2026-09-10) | TBD | `lazyweb_health` |
| `similarweb` | Similarweb | TBD | TBD | `get-websites-website-rank` |
| `mobbin` | Mobbin | TBD | TBD | `search_screens` |
| `semrush` | Semrush | TBD | TBD | `domain_overview` |
| `tavily` | Tavily | TBD | TBD | `tavily_search` |
| `apify` | Apify | TBD | TBD | `search-actors` |

Namespaces are what the host showed in real sessions; a differently-named connection (an org's custom Atlassian server, a self-hosted Figma proxy) may expose a different prefix — that is what 1b is for. A declared connector that is **not connected** is the user's decision: say which tab to connect it in, do not search the registry for it (Step 2 is for products the plugin does not declare).

**Not declared on purpose:** Tableau (a local MCP server the user runs; in hosted sessions it appears as `mcp__remote-devices__Tableau__*`), Notion, Slack, Obsidian, and an organisation's own code-search server (a GitLab indexer reachable only over a VPN, bridged locally like Tableau — the user describes it in `local-context.md` under Integrations & Data Sources) — detected by pattern only.

**Shared-context providers (since v3.10.0).** A team's or an organisation's core knowledge served by an MCP server — often reachable only over a VPN and bridged locally — is not declared here either: each provider is described by its own manifest and registered per user (`context-provider-protocol.md` §3). Detect it by the contract, not by a name: a server exposing `vault_search` and `vault_get_note` speaks `vault/v1`. Its local folders are behind the plugin's write boundary (§7 there).

**Optional research connectors (v3.3.0).** `lazyweb`, `similarweb`, `mobbin`, `semrush`, `tavily`, `apify` are declared so the Connectors tab shows them, but no skill requires them: `product-landscape` and `flow-walkthrough` say in one line which optional sources are present and continue without the rest. Each is a paid or account service the user registers for; keys live in the host's connector configuration, never in the plugin. `tavily` matters on hosts without a built-in web search (Codex, ChatGPT); `apify` is the only route to Google Play charts and reviews.

**The tools registry (v4.2.0).** Which of these connectors — and which other tools — the user has, and how to connect a missing one, is kept in the tools registry (`tool-registry.md`, owned by `knowledge-library`): a scan of the names on this machine and in the session, and the one line a skill may say at its step when a tool would help (§4 there). The chain below decides how to *reach* a product; the registry remembers what the user has and what they declined.

**1b. Pattern detection.** For anything not covered by 1a — or when the declared namespace is absent but the product might still be connected under another name — look at the available tools. MCP tools follow the pattern `mcp__<id>__<tool_name>`. Common connectors:

| Product | Tool pattern to look for | Example tools |
|---------|-------------------------|---------------|
| Jira | `mcp__*__*Jira*` | `searchJiraIssuesUsingJql`, `createJiraIssue` |
| Confluence | `mcp__*__*Confluence*` | `getConfluenceContent`, `createConfluenceContent`, `searchConfluence` (v2 — 1c) |
| Google Drive | `mcp__*__*drive*`, `mcp__*__*gdrive*` | `list_files`, `read_file`, `search_files` |
| Figma | `mcp__*__get_screenshot`, `mcp__*__get_design_context` | `get_screenshot`, `get_metadata` |
| Notion | `mcp__*__notion-*` | `notion-search`, `notion-create-pages` |
| Tableau | `mcp__*__list-workbooks`, `mcp__*__query-datasource`, `mcp__*__get-view-data`, `mcp__*__get-view-image` | `list-workbooks`, `query-datasource`, `get-view-data`, `get-view-image`, `search-content`, `list-pulse-metric-definitions-from-definition-ids`, `list-pulse-metrics-from-metric-ids`, `generate-pulse-insight-brief`, `generate-pulse-metric-value-insight-bundle` |
| Google Calendar | `mcp__*__list_events`, `mcp__*__list_calendars` | `list_events`, `get_event`, `create_event` |
| Gmail | `mcp__*__search_threads`, `mcp__*__list_labels` | `search_threads`, `get_thread`, `create_draft` |
| Fireflies | `mcp__*__fireflies_*`, `mcp__*__get_transcripts` | `fireflies_get_transcripts`, `fireflies_search` |
| Code search over the organisation's repositories (a GitLab indexer) | `mcp__*__search_code`, `mcp__*__find_definition`, `mcp__*__get_file` | `search_code`, `find_definition`, `get_file` |

**If found** → use the MCP tools directly. Proceed with the skill workflow.

> **Provenance:** when a datapoint could have come from either a declared connector or a pattern-detected one, name the actual server in the artifact's source marker (e.g. `Atlassian_MCP`), not the product — the user can then audit which connection answered.

**1c. Atlassian MCP v2 (since v4.11.0; the only Atlassian server the plugin speaks since v4.15.0).** `.mcp.json` declares v2 (`https://mcp.atlassian.com/v2/mcp`). Atlassian switches v1 (`https://mcp.atlassian.com/v1/mcp`, «Atlassian Rovo») off on 2027-03-01. Skills and protocols name only the v2 tools and pass only their inputs; the plugin carries no v1 call shapes. Tell the versions apart by an observed tool, not by the server's name: `getConfluenceContent`, `discover` or `executeRead` → v2. **Only v1 in the session** (`getConfluencePage` and no v2 tool) — a user who connected Atlassian before v4.11.0: say in one line that Atlassian has to be reconnected once (the plugin's **Connectors** tab) and go on without it, by the fallback chain below (Step 2 → Step 3); never call a v1 tool, read or write. **Both sets in one session** → use v2 and say nothing about reconnecting: the user is already on v2, and the v1 server usually comes from another installed plugin that still declares it (measured 2026-11-26 in a Claude Code 2.1.332 cloud session: `mcp__atlassian__*` on v1 beside `mcp__Atlassian_MCP__*` on v2). On v2 a tool that is not primary runs through `executeRead` / `executeWrite` / `executeDestructive` with `name`, `cloudId` beside it (top level) and a flat `inputs` object; `discover` returns its inputs (verified for every row below with `discover` on 2026-11-25 and, for the write rows, on 2026-11-27; every read of the table was run on a live v2 site on 2026-11-26, and on 2026-11-27 the writes: a private page created, labelled, updated by an append edit with a dry run first, commented on; two issues created with labels, the Team field and a component, edited, linked, commented on and moved through two transitions — the byte-sending half of an upload was not, see the attachment rows). Seven differences change the outcome without an error, so they are mandatory:

1. **Read a page with `detail: "full"`.** `getConfluenceContent` defaults to `detail: "summary"` — an excerpt of a few hundred characters (measured 2026-10-29: a 3136-word page came back as a ~300-character excerpt). A skill that reads requirements, a concept or a library page without it works on the excerpt.
2. **Update with a fresh `snapshotToken`.** `updateConfluenceContent` takes the token from `getConfluenceContent(draft: true, detail: "full")` — a read without `draft: true` returns the published version's token (`v:…`, not the draft's `d1:…`), which the tool does not take as the base of a classic page; a stale token means re-read and re-apply the change, never resend the same payload. Each update returns the next token.
3. **Create a page, in a space by its numeric id.** `createConfluenceContent` prefers a live doc unless `contentType: "page"` is passed, and takes `parent: {spaceId}` (plus `parentContentId` for a child of a page or folder), not a space key: resolve `product.confluence_space` with `listConfluenceSpaces` (`keys`) first.
4. **Read custom fields explicitly.** `getJiraIssue` and `searchJiraIssuesUsingJql` default to the `compact` view, which drops custom fields (the Team field, story points): pass `fields: ["customfield_…"]` when the ids are known, `view: "evidence"` on one issue when they are not. They come back under `fields.customFields`, keyed by the field's display name, each `{"id": "customfield_N", "value": …}`, and a field with no value is absent. `view: "evidence"` also returns every comment in full (measured 2026-11-26: one epic — 98 000 characters, 94 000 of them comments), so it is never the way to custom fields in a search over many issues: `jira-data-protocol.md` → Large-response extraction.
5. **Ping with `getAccessibleAtlassianResources`.** `listJiraProjects` and `listConfluenceSpaces` are not primary tools on v2; their absence is not a missing connector.
6. **A multi-value field is replaced, not appended.** `editJiraIssue` sets labels, components, fix versions and any multi-value custom field to exactly the list it is sent: read the issue's current list first and send it whole with the change (adding `q3` to `[web, mobile]` is `labels: ["web", "mobile", "q3"]`, never `["q3"]`).
7. **A link reads inward → outward.** `createJiraIssueLink` with `linkType: "Blocks"` makes `inwardIssue` block `outwardIssue`: the blocker is `inwardIssue`. «Design blocks BE» is `inwardIssue: <Design>`, `outwardIssue: <BE>`. Swapped keys create the opposite dependency, and the call succeeds.

| v2 | v2 call | What to pass |
|---|---|---|
| `getConfluenceContent` | primary | `contentId` or `contentUrl` (the tool's schema on 2026-12-30, which takes no other name; on 2026-10-29 the same inputs were `content_id` / `content_url` — pass the names the session's tool lists); `detail: "full"` for the body; `content_format: "html"` (the default) before an edit; `draft: true` for the token of an update; returns `snapshotToken` |
| `createConfluenceContent` | primary | `contentType: "page"` explicitly (the tool itself prefers `live_doc`); `parent: {spaceId}` — the numeric id (`listConfluenceSpaces`, `keys`) — plus `parentContentId` for a child of a page or folder, or `parent: {parentContentUrl}`; `body: {format: "html" \| "markdown", value}`; `private: true` for a page only its author sees; `draft: true` for an unpublished page; no labels — add them after the create with `addLabelsToConfluenceContent`; before writing, once per task: the space instructions (`getConfluenceSpace`, `executeRead`) and the format guide (`getContentFormatGuide`, `executeRead`, `inputs: {toolName: "createConfluencePage"}`; it ends by naming a second reference to read before a new page is composed — the same call with `reference: "page-html/v1/embeddings"` — and says that Confluence storage XML such as `<ac:structured-macro>` renders as raw text). `metadata.hasSpaceInstructions: false` on a read of a page of that space means there are no space instructions to fetch |
| `updateConfluenceContent` | primary | `contentId`; `snapshotToken` required; `body` for the whole page, or `edits[]` for a granular change — an append is `[{"name": "appendNodeToEnd", "value": "<p>…</p>"}]` (measured 2026-11-27), `insertNodeAfter` / `replaceNode` / `deleteNode` take the target's `localId` from the HTML read; `dryRun: true` validates and returns the resulting HTML without saving; without `draft: true` the update publishes; `versionMessage` for the version's comment |
| `searchConfluence` | primary | the same CQL; `cursor` for the next page |
| `getConfluenceContent` on a database (since v4.30.0) | primary | the database's link or id, `content_format: "csv"`, no `detail` — three blocks split by an empty line: the fields, the views, the entries with `_id` first (measured 2026-12-30); `references/hypothesis-bank-protocol.md` §7 |
| `updateConfluenceContent` on a database (since v4.30.0) | primary | `contentId`, `body: {format: "csv", value: <the edit envelope>}`, no `snapshotToken`; the envelope by the tool's own guide — `getContentFormatGuide` (`executeRead`, `toolName: "updateConfluenceDatabase"`; to create one: `"createConfluenceDatabase"`), read before the first database write of a run. The schema and the guide as read on 2026-12-30; **not measured by a live write** — read back and compare after the first write |
| `updateConfluenceContent` — a new title (since v4.30.0) | primary | `title` beside `contentId` and the fresh `snapshotToken` — by the tool's schema on 2026-12-30, not measured by a live write; the epic chain still never renames a page by itself (`epic-chain-protocol.md`) |
| `moveConfluenceContent` (since v4.30.0) | `executeWrite` | `id`, `position: "append"`, `targetId` — the page under another page or folder; listed by `discover` on 2026-12-30, not measured by a live write: a refusal is said, the page stays where it is |
| `listConfluenceSpaces` / `getConfluenceSpace` / `getConfluencePersonalSpace` | `executeRead` | `keys` or `ids`; `type` (`global`, `personal`) |
| `createConfluenceComment` | `executeWrite` | `contentId`, `commentType: "footer"` (or `"inline"` with `inlineSelection`), `body: {format: "markdown" \| "html", value}` — at most 4096 characters; a reply: `parentCommentId` instead of `contentId` |
| `addLabelsToConfluenceContent` | `executeWrite` | `contentId`, `labels: [{name}]` — 1–50, no whitespace in a name; adds, never replaces; the only way to label a page on v2 (`planning-core.md` §2: `feature`, `epic`, `q{N}-{year}`) |
| `createConfluenceAttachment` | `executeWrite` | `contentId`, `localFilePath`, `fileSize`; returns `uploadUrl` (`https://<site>/wiki/api/v2/content/<id>/attachment-upload`), a `mediaToken` that lives five minutes, and an `uploadCommand` — a `curl` with that token in its command line; the bytes go from a shell that reaches the site (a cloud session's proxy refused it on 2026-11-27), by the rules of `visual-annotation-protocol.md` Step V-6 |
| `createJiraIssue` | primary | `projectKey`, `summary`, `issueType` (a name: `Task`, `Bug`, `Story`, …); `assignee` (an account id), `priority`, `labels`, `parent` (the epic's or parent's key) top-level; `description` with `contentFormat: "markdown"` (the default) or `"html"`; every other field — components, the Team field, fix versions — in `additional_fields`, keyed by the field's name or `customfield_N` (`{"components": [{"name": "…"}], "Team": "<the team's id>"}` — the Team field takes the team's id, a name is refused as «a non-existing team»; measured 2026-11-27); `assignToSprint` (an id, an exact name or `"active"`). The reporter is the connected user; a project whose create screen has no Reporter refuses it in `additional_fields` («not found in the project's issue type metadata») — set another reporter after the create with `editJiraIssue`. A rejected create created nothing and comes back with `problems`, `allowedValues` and a `repairHint` |
| `editJiraIssue` | primary | `issueIdOrKey`; `fields` and `additional_fields` as on create; `fields.reporter` is `{"accountId": "…"}` — a bare account id string was refused as «Reporter is required» on 2026-11-27, though the tool's description says it is taken; multi-value fields are replaced (point 6); a change of issue type within one hierarchy level is `fields: {issuetype: {name: "…"}}`; status and sprint are not here — `transitionJiraIssue` |
| `convertJiraIssueHierarchy` | `executeWrite` | Task ↔ Sub-task (a change of hierarchy level) only; inputs from `discover` |
| `transitionJiraIssue`, `listJiraIssueTransitions` | primary / `executeRead` | `issueIdOrKey`, `transitionId` from the list, or `transitionName` — the transition's own name («Add to backlog», «Close»), not its target status; `sprintId` or `assignToBacklog: true` moves the issue too; returns the status it landed in; a comment passed in `update` may be dropped without an error — use `addOrEditJiraIssueComment` |
| `addOrEditJiraIssueComment`, `listJiraIssueComments` | primary | `issueIdOrKey`, `commentBody` (markdown by default); `commentId` edits — the whole body is replaced; returns the `commentId` |
| `uploadAttachmentToJiraIssue` | `executeWrite` | two phases: `issueIdOrKey` + an absolute `filePath` → a `collection` and an `uploadCommand` (a `curl` to `https://api.media.atlassian.com/file/binary` with a short-lived token in its command line) to run in a shell that reaches that host — Step V-6 — which prints a `fileId`; then the same call with `fileId` attaches it. To embed the file in a description or a comment instead, stop after phase 1 and pass `inlineFileId` + `inlineFileCollection` to `editJiraIssue` / `addOrEditJiraIssueComment` with `contentFormat: "html"` |
| `createJiraIssueLink`, `listJiraIssueLinkTypes` | `executeWrite` / `executeRead` | `linkType` (a name, e.g. `Blocks`), `inwardIssue` — the blocker (point 7), `outwardIssue`; `createJiraIssueRemoteIssueLink` (`issueIdOrKey`, `url`, `title`) for a link to a page or a URL |
| `getJiraIssue`, `searchJiraIssuesUsingJql` | primary | `fields: ["customfield_…"]` for custom fields (`view: "evidence"` on one issue when the ids are unknown — it brings the comments too); they come under `fields.customFields`, by display name, as `{id, value}` |
| `lookupJiraAccountId` | `executeRead` | `query` (a name or an email); an assignee: `listJiraIssueAssignableUsers` (`project` or `issueKey`) |
| `listJiraProjects` | `executeRead` | `action` defaults to `view`; `browse` / `create` narrow it; `query` by key or name |
| `listJiraProjectIssueTypesMetadata` | `executeRead` | `projectIdOrKey`; each type's `id` goes to the next row |
| `getJiraIssueTypeMetaWithFields` | `executeRead` | `projectIdOrKey`, `issueTypeId`; `requiredFieldsOnly: false` for every field |
| `listJiraProjectComponents` | `executeRead` | `projectIdOrKey`; the valid component names before `components` is set |
| `getAccessibleAtlassianResources`, `atlassianUserInfo` | primary | pass the `cloudId` explicitly on every call |

**Atlassian Artifacts (v2 only, since v4.3.0).** A deck or a dashboard published to the company's tenant: `createArtifactsUpload` → the bytes to its pre-signed link → `publishArtifact` (with an existing `id` — its next version) → `getArtifact`; `shareArtifact` / `revokeArtifactShare` to named users, groups or teams; `listArtifacts`. All through `executeWrite` / `executeRead`, with the inputs `discover` returns; the upload needs SHELL. The procedure, the record and the questions: `artifact-publishing.md` §8.

The write gate covers `createJiraIssue`, `editJiraIssue`, `createConfluenceContent` and `updateConfluenceContent` (`hooks/hooks.json`, `artifact-style-gate.md` → Host write gate). It also keeps the v1 names `createConfluencePage` and `updateConfluencePage`: the plugin never calls them, but another installed plugin may still bring a v1 server into the session, and the gate asks before a write whichever server makes it. `executeWrite` (comments, links, labels, attachments, transitions through it) is not gated, as decided in v4.11.0 — the skill's own confirmation before each Jira or Confluence write covers it.

### Step 2: Search for an MCP server

If no connector is available for the needed product, search the MCP registry.

**Action**: Call `search_mcp_registry` with relevant keywords for the product:

```
search_mcp_registry(["product-name", "category-keyword"])
```

Examples:
- Google Drive → `["google-drive", "gdrive", "google docs"]`
- Tableau → `["tableau", "analytics", "dashboard"]`
- GPT/OpenAI → `["openai", "gpt", "ai"]`
- Gemini → `["gemini", "google-ai"]`
- Slack → `["slack", "messaging"]`
- GitHub → `["github", "git", "repository"]`

**If found** → call `suggest_connectors` to recommend the user installs it. Explain what it does and why the skill needs it. Wait for the user to connect before proceeding. A search the user asked for themselves («знайди інструмент для …») keeps what they pick in the tools registry (`tool-registry.md` §3 item 4); its keywords are public words only.

**If the MCP server exists but lacks the specific functionality needed** → proceed to Step 3.

### Step 3: Fall back to browser

If no MCP connector or server covers the needed functionality, use Claude in Chrome to interact with the product's web interface directly.

**Action**: Use browser tools in this order:

1. `navigate` — open the product's web URL
2. `read_page` / `get_page_text` — read the current page content
3. `form_input` — fill in forms, search fields
4. `computer` — click buttons, interact with UI elements
5. `find` — locate specific elements on the page
6. `javascript_tool` — execute JS for advanced interactions

**Guidelines for browser fallback**:
- Always navigate to the product first before attempting interactions
- Use `read_page` to understand page structure before clicking
- Prefer direct URLs when possible (e.g., `https://your-domain.atlassian.net/wiki/spaces/SPACE/pages/PAGE_ID`, `https://drive.google.com/file/d/FILE_ID`)
- If the user needs to log in, ask them to do so first and then retry
- Be mindful of rate limits on web applications

**Driving the product itself** (walking a customer journey step by step, on web, desktop or a phone) is not an integration fallback — it is its own protocol: `references/app-drive-protocol.md`, owned by `flow-walkthrough`.

---

## Decision Flow Summary

```
Need to interact with [Product X]
    │
    ├─ Is there an MCP connector in session?
    │   ├─ YES → Use MCP tools ✅
    │   └─ NO ↓
    │
    ├─ Search MCP registry for [Product X]
    │   ├─ FOUND → suggest_connectors, wait for install ✅
    │   └─ NOT FOUND (or missing features) ↓
    │
    └─ Use Claude in Chrome browser tools 🌐
```

## Per-product tool guidance — Tableau

If the Tableau MCP connector is available, choose the tool by task:

| Task | Tool | When to use |
|------|------|-------------|
| Find a workbook/dashboard by name | `search-content` (filter `contentTypes=workbook,view`) | User named the dashboard in words, ID unknown |
| List workbooks in a project | `list-workbooks` (filter `projectName`) | Inventory, validating URLs from `local-context.md` |
| Pull tabular data from a view | `get-view-data` | A/B test results, funnel metrics, exact numbers |
| Pull a dashboard image | `get-view-image` | Export into a report/handoff/presentation |
| Run an SQL query against a published datasource | `query-datasource` | Custom slice not exposed in any view |
| List Pulse metrics for the product | `list-pulse-metric-definitions-from-definition-ids` + `list-pulse-metrics-from-metric-ids` | Health check, monitoring of key metrics |
| Insights for a Pulse metric | `generate-pulse-insight-brief` / `generate-pulse-metric-value-insight-bundle` | "What's interesting about [metric] right now?" |

**Browser fallback** is still used for interactive dashboards with complex filters that cannot be set through Tableau API parameters, and when the user provided only a URL with no parsing surface.

When logging the data source in any report's Sources section, mark Tableau-sourced data as `tableau-mcp` (used MCP) or `tableau-web` (used browser fallback) so the user can audit which method retrieved each datapoint.

---

## Applying This Strategy

Every skill MUST follow this chain before interacting with any external product. In practice:

1. At the **start of a skill execution**, inventory which external products are needed
2. For each product, run through the fallback chain
3. If multiple products need browser fallback, handle them one at a time
4. Log which integration method was used so the user knows how data was retrieved

**Informing the user**: When falling back to browser, briefly let the user know:
> "I don't have a direct connector for [Product], so I'll use the browser to access it."

This keeps things transparent without overloading the user with technical details.
