# host-profiles.md

> Shared reference. The plugin runs on more than one host (Claude Code / Cowork, Codex CLI, ChatGPT, Codex Cloud). Hosts differ in what they *can do*, not in what the skills *mean*. This file defines how a skill learns which capabilities it has and what each contour does when a capability is missing. Consumed by `persistent-storage.md`, `subagent-delegation.md`, `artifact-style-gate.md`, `integration-strategy.md` and by any skill's Step 0.
>
> **Rule of the file:** never branch on a brand name. Branch on an **observed capability**. A host that grows a capability tomorrow then works without a plugin change.

## 1. The capabilities that matter

| Capability | How to observe it | If absent |
|---|---|---|
| **FS** — a filesystem the user's data survives in | a file-read/write tool is present *and* a home-like path resolves (`~/.grow-pm/`, or a connected folder) | `persistent-storage.md` → storage mode `connector` or `session` |
| **SHELL** — running commands / scripts | a bash-like tool is present | no `scripts/*.py`; every deterministic step degrades to prose the model executes |
| **SUBAGENT** — spawning an independent agent with a fresh context | an agent/task tool is present **and** the host spawns without asking the user each time | `subagent-delegation.md` → inline passes; `artifact-style-gate.md` → sequential lens passes |
| **MCP** — connector tools in the session | tools matching `mcp__<id>__<tool>` are listed | `integration-strategy.md` Step 2 → Step 3 |
| **HOOKS** — deterministic host-side gates | the SessionStart digest `GROW_PM_SESSION` is present in context | `local-context-protocol.md` Step 0a runs in full; the host write gate's second check is missing (the skill's own confirmation runs either way, ↳ row) |
| ↳ **the host write gate** (since v4.1.0 never read from the digest) | — nothing in the session proves it: the digest shows only that SessionStart ran, and the gate can be off (`--write-gate off`) or paused for a bulk job (`--write-gate pause <minutes>`: the Jira/Confluence question only, at most 240 minutes), fail open, or never match a host's tool names (Codex lists `apply_patch` and `mcp__codex_apps__<app>_<tool>` in lower case — by the matchers of `hooks/hooks.json` those would not fire; not measured in a run) | **on every host** the skill asks its own go-ahead before a Jira or Confluence write, showing the three-point checklist (`artifact-style-gate.md` → Host write gate); where the host gate fires it asks a second time — a second answer costs one click, a missing one writes without the user |
| **APP-DRIVE** — a tool that can observe a running product and act on it | browser tools, app-scoped screenshot/click tools, full-screen control tools, or `adb`/`simctl` through SHELL — levels in `app-drive-protocol.md` §1 | `app-drive-protocol.md` §6 → user-driven variant (the user walks and pastes screenshots) |

**Five more say where a result can go (since v4.1.0).** **ARTIFACT** (a page at a link), **DOCS** (a live document the user and the agent edit), **WIDGET** (a visual inside the conversation), **SCHEDULE** (a recurring run the agent can create), **RESEARCH** (a built-in research pass with sources). How to observe each, what goes there, the question before anything is published and what to do without them: `native-surfaces.md` §1–§5. Without them every skill writes a file, as before v4.1.0.

**Do not ask the user which host they are on.** Every row above is observable from the session itself.

## 2. Profiles

Profiles are shorthand for a capability set. They are documentation, not a switch.

| Profile | FS | SHELL | SUBAGENT | MCP | HOOKS | APP-DRIVE | Notes |
|---|---|---|---|---|---|---|---|
| `claude-cowork` | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ web / desktop-background / foreground (measured 2026-09-10) | Reference host. Everything in the plugin is defined against it. |
| `codex-cli` | ✅ | ✅ | ⚠️ | ✅ | ⚠️ SessionStart seen once the hooks were trusted (measured 2026-10-29, 0.153.2); PreToolUse not measured | ⚠️ assumed | Codex spawns a subagent only on an explicit user request → treat SUBAGENT as absent unless the user asked for it (on 2026-10-29 it listed a `spawn_agent` tool; spawning without a request is not measured). Plugin agents (`agents/*.md`) are not loaded. A plugin's hooks run once the user has trusted them in Codex (§7): the SessionStart digest arrives. The host write gate is not measured here — and is never relied on anywhere (§1). The Codex **desktop app** is the same profile, except that it matches `.mcp.json` connectors by name like Claude does (the CLI does not — §7). |
| `chatgpt` | ❌ | ❌ | ❌ | ✅ | ❌ | ⚠️ web only, assumed | ChatGPT on **web / mobile**: skills and connectors only; the storage, vault and script contours are unavailable. The ChatGPT **desktop app** is the Codex app's bundle (`com.openai.codex`, measured 2026-10-29) and attaches local folders read/write in a Local Project (vendor doc) — observe FS as present and apply the `codex-cli` row; its chat lists a different tool set from Codex CLI (`native-surfaces.md` §7). The plugin has not been run on either surface: derived, not measured. |
| `codex-cloud` | ⚠️ | ✅ | ⚠️ | ? | ❌ | ❌ | Its own sandbox filesystem — **not** the user's `~/.grow-pm/`. Treat FS as present but empty: never assume prior state, always write results back through a connector or the repo. |

The **measured / assumed** marks in this file (and **vendor**, §7) say how a host fact is known. They are not the evidence classes of `pm-mental-model.md` §4 (since v3.8.0) and never label a claim in an artifact.

## 3. Step 0-host — the host check

Any skill that touches storage, subagents or scripts runs this before its first real step. It is three lines of reasoning, not a tool call:

1. Look at the tool list actually available in this session.
2. Mark the six capabilities from §1 as present / absent — and the surface capabilities your output step uses (`native-surfaces.md` §1). The host write gate is never marked from the digest: before a Jira or Confluence write the skill confirms itself on every host (§1).
3. Carry that mark for the whole run — do not re-derive it per step.

Then, and only then, resolve the contours that depend on it (storage mode, delegation mode, gate mode).

**Report once, not repeatedly.** When a capability the user's request needs is absent, say it in one line at the start — "no local storage on this host, the artifact will be delivered in the chat and not saved to the vault" — and continue. Never fail silently, and never repeat the caveat in every step.

## 4. What each contour does per capability

| Contour | Full | Degraded | Unavailable |
|---|---|---|---|
| Config (`local-context.md`) | read from `~/.grow-pm/` | read from a connected folder / an uploaded file / a connector document | ask the user for the three fields the current skill actually needs; never run full onboarding |
| Artifact storage | `~/.grow-pm/` + vault mirror | connector-backed root (Drive folder / Confluence space) | session-only + mandatory export at the end |
| Quality gate | two checker subagents, distinct lenses | sequential inline lens passes, role reset between them | single self-check, marked as reduced independence |
| Fan-out reads | parallel `extractor` subagents | sequential batches inline | fewer sources, stated explicitly |
| Deterministic scripts | `scripts/*.py` | the same logic as prose steps | — |
| Context store (`ctx`, since v3.11.0) | SHELL: `scripts/ctx.py` — records, sync of direct edits, card, digest line; since v3.12.0 `ctx read` at Step 0c, lifecycle, freshness; since v3.15.0 slots and the cascade in `ctx read`, `ctx explain`, `ctx slot …` | FS without SHELL: edit `local-context.md` as before; Step 0c reads `INDEX.md` and the manifest's records whole; a later `ctx` run on a host with a shell imports the edits; since v3.15.0 the slot catalogue is read and each slot looked for under all its names, with no cascade and no `explain` (`context-protocol.md` §9) | no FS: no store (`storage_mode: session`) |
| Context repositories (`ctx repo`, `ctx provider`, since v3.13.0) | SHELL: `scripts/ctx.py`. The network use of `ctx` is in `repo status` and `provider adopt`, `plan`, `apply` and `sync` (the daily sync of v3.14.0, run from Step 0c of every skill — the hook is not involved): a handshake and one `vault_get_note` of the repository's blocks file over http(s); the core folder is read when the server does not answer — and, since v3.16.0, in `search` (row below). Since v4.9.1 only an approved address is reached — https, and http only to this computer (`context-provider-protocol.md` §13); a host that cannot write `~/.grow-pm` (a read-only Codex sandbox) cannot create the trust file — while no other host has, every server is refused (`файлу довіри ще немає`, with where to approve) and nothing is sent; once another host created it, its approvals hold there too. The SessionStart hook never goes to the network | MCP without SHELL: the blocks file can be read with the host's own `vault_get_note`; nothing merges it, the user's edits stay in `local-context.md` | no SHELL and no MCP: the blocks stay as they are (`context-provider-protocol.md` §12.10) |
| The copy of a core (`ctx repo copy`, since v3.24.0) | SHELL: `scripts/ctx.py repo copy <id>` — a pass in the foreground; the daily sync starts the same pass as a background process that outlives it (`context-provider-protocol.md` §12.12) | a host whose process does not outlive the command cuts the background pass (it resumes in an hour); a sandbox with no network → `unreachable` | no SHELL: no copy — the skills read the server in prose, as before |
| The vault — `ctx graph`, `ctx audit`, `ctx vault normalize` (since v4.0.0) | SHELL: `scripts/ctx.py` over the section index and the downloaded notes of your layer; no network | — | no SHELL: none of them — the normaliser has no prose mode (§5) |
| The local MCP — `ctx serve` (since v4.0.0) | a host that starts a local MCP server from its config (Claude Desktop, Cowork, Codex CLI `codex mcp add`): the tools of `vault/v1` over the plugin's index, for a session that has no shell | — | a host that starts no local server: none |
| Search (Step 0.5, since v3.16.0; `search-protocol.md` §12) | SHELL: `ctx search` — the section index in `<home>/.grow-pm/index/` (the plugin folder of every vault, the local core folder of every registration), a registered local index (SQLite, read only) and the server of a repository whose folder is not on disk; its only network use is `vault_search` and `vault_get_note` on such a server, 20 s a source and 60 s in all. The rating is the session model's own, so it needs no SUBAGENT. Without a context store the same search, without the memory of choices. The SessionStart hook reads only the index's `index.json` and never goes to the network | FS without SHELL: the words of the request looked for in the plugin folder and the core folders, file by file — under a core folder without what its registration's `exclude:` names (since v4.4.0, `search-protocol.md` §12) —, the same rating and block of variants; a choice is not remembered. MCP without FS: `vault_search` of each reachable provider, one call per variant | no FS, no SHELL, no MCP: Step 0.5 is skipped — say so once when the request needed the base |
| Write gate | the skill's own confirmation before the write step, with the three-point checklist — on every host (§1) — plus the PreToolUse hook (`ask`) as a second check where it fires | the skill's own confirmation alone | — |
| Structured questions (`AskUserQuestion`: onboarding, Step 0i role, template choice) | the host's option picker (2–4 options per question, up to 4 questions per call) | a numbered list in chat; the answer is parsed from the user's reply (a number or the text) | — (no capability mark needed: every host can ask in plain text) |
| Product drive (`flow-walkthrough`) | best level per `app-drive-protocol.md` §1 | a lower level (foreground instead of background; sequential compare) | user-driven variant — the user walks, the agent logs |

## 5. Contours that have no meaningful degraded mode

These need FS. On a host without it, the skill says so in one line and stops instead of pretending:

- `focus-advisor` → Focus Board (`~/.grow-pm/focus/`)
- `experiment-tracker` → `registry.yaml`
- `hypothesis-bank` (since v4.30.0) → the bank `~/.grow-pm/hypotheses/{product_slug}.json`, written by `scripts/hypothesis_bank.py` alone — FS and SHELL; without them the skill reads a pasted list and prepares a decision session's agenda, and says the result is not kept
- the whole People contour (`one-on-one`, `performance-review`, `delegation-coach`, `offboarding-guide`, `hiring-designer`) → person profiles are strictly local by `people-context-protocol.md`
- `template-library`, `knowledge-library` → local library and glossary
- `ctx entity apply` (`context-navigator`, since v3.20.0) → writes bridges into the user's notes with a snapshot and `ctx undo`; it needs FS and SHELL — never written by hand in its place
- The inbox, `ctx show`, `ctx health`, `ctx snapshot import` (since v3.21.0, `context-protocol.md` §5i–§5j) → need FS and SHELL with a store; without them a skill asks «Знайшов нове: … Зберегти?» as before and edits `local-context.md` on «так» (`local-context-protocol.md` → Context Enrichment), and `/grow-product-manager:context` says in one line that it needs the store
- The configurator's bootstrap, `ctx validate --recheck`, `ctx consolidate` (since v3.22.0, `context-protocol.md` §5k–§5m) → the connectors are read by the skill on any host with MCP; the table, the recheck and the consolidation need FS and SHELL with a store. Without SHELL the configurator reads the same connectors by `context-observe.md`, applies the same rules in prose (what each source may give, the thresholds, low confidence never written without asking) and shows the same table, then writes Step 16c's `local-context.md` on «так» — no store, so no source per field; recheck and consolidate are offered only where `ctx` runs. Without MCP the five questions are typed answers
- The declared overlay, the core's suggestions, `ctx history`, `ctx identity`, `ctx repo kit-check | add` (since v3.23.0, `context-protocol.md` §5n–§5r) → FS and SHELL with a store: the overlay is laid by `ctx` after every apply and sync. Without SHELL a skill reads `{store}/overlays/<repo>.yaml` as text and applies its `ignore` and `replace` in its answer in prose (the core's text for that part is set aside, with the operation's reason); nothing is laid, held or asked, there is no history and no proposal from the core, and a kit is connected by `context-connect`'s flow. Codex CLI: the same commands (a Codex that runs no plugin hooks shows no digest line).

- `ctx vault normalize` (since v4.0.0, `context-protocol.md` §5s) → writes many notes of the user's layer, each with a snapshot and `ctx undo`; it needs FS and SHELL with a store in the vault — never done by hand in its place. `ctx audit` and `ctx graph` need SHELL too; a host without one reaches the graph through `ctx serve` when it can start a local MCP server.

Read-only modes of these skills still work when the user pastes the data into the session.

## 6. Path variables

`${PLUGIN_ROOT}` is the portable variable (Agent Plugins 1.0); `${CLAUDE_PLUGIN_ROOT}` is the Claude-specific one. Anything that needs the plugin root resolves in this order:

1. `${PLUGIN_ROOT}`
2. `${CLAUDE_PLUGIN_ROOT}`
3. the directory that contains `skills/`, found by walking up from the current skill's folder

Never hardcode an absolute path, and never assume either variable expanded — a literal `${...}` left in the text means the host did not define it, which is signal, not an error to hide.

## 7. Known host gaps (v3.0.0)

Each item names its source — **measured** (this plugin's pilot, Codex CLI 0.153.2, September 2026; details in `Codex-Compat-Findings.md` in the design workspace) or **vendor** (a Codex/ChatGPT document or issue). A host limitation with neither source does not belong here, in README, or in a release note.

- **Codex refreshes Git marketplaces only when it starts** — on plugin startup and on `codex plugin list` — and then refreshes the installed plugin cache; it does not check periodically while the app stays open. *Vendor:* openai/codex#17425, openai/codex#38401. After a release: restart Codex, or `codex plugin marketplace upgrade <name>` + `codex plugin add …` — `codex plugin marketplace add` on a marketplace that is already configured only reports it and does not refresh it (measured, codex-cli 0.153.2, v3.10.1). Run these commands from a folder without a project-local `.codex/config.toml`: Codex merges one from the current folder, and a repository-root copy that declares a server by `url` where the global config declares it as a command stops every command with "url is not supported for stdio". *(An earlier note here said "no auto-update" — that was an app left open across a merge.)*
- **ChatGPT on web / mobile has no filesystem; the ChatGPT desktop app's Local Projects attach local folders read/write.** *Vendor:* Projects docs. The plugin has not been run on either surface — the `chatgpt` profile is derived.

Measured on Claude Cowork (2026-09-10, this plugin's flow-walkthrough spike):

- **Background window capture fails for iPhone apps running on a Mac** (apps installed from the Mac App Store on Apple Silicon) — they are driven at the `foreground` level only (`app-drive-protocol.md` §2).
- **Transparent overlay windows of utilities block clicks** (a grammar checker's floating window did); quit them for the run.
- **An App Store build can never run in the iOS Simulator** — it is a device binary; a simulator build from the mobile team is needed.

Measured on Claude Code (2.1.292, v3.10.1):

- **Claude Code caps the skill listing at 1% of the context window** (4 characters per token; setting `skillListingBudgetFraction`, env `SLASH_COMMAND_TOOL_CHAR_BUDGET`). Over the cap it keeps the host's bundled skills whole, ranks every other skill by use (a count with a one-week half-life) and gives descriptions in that order while they fit; the rest are listed **by name only**, and the model routes on the name. On a machine with about 150 skills, 16 of the plugin's 33 skills showed names only, and they explained 8 of 10 trigger misses. Hence, since v3.10.1: each description within 400 characters and all of them within 10,000 (validator check 12), the full trigger list in each skill's `## Routing` section, and trigger evals run twice — as the host lists skills, and with every description visible. A user who sees misrouting can raise `skillListingBudgetFraction` in `~/.claude/settings.json` or disable unused plugins with `/skills`. **Since v4.21.0 the SessionStart digest ends with a routing line** (`routing-map.md`): the words that route to a skill whose name does not say them, in context whatever the listing shows — a guard inside a visible neighbour's description cannot do that job (measured 2026-12-01: two guards in `task-creator` left «опиши епік» there). `testing/trigger_claude.py --mode names` lists every skill by name only, to measure it on any machine.

Measured on Codex CLI:

- **Codex shares one ~15,000-character budget across every listed skill's `description`** (measured: 80 skills → ~190 characters each; this plugin alone → ~530). The warning is literal: *"Skill descriptions were shortened to fit the skills context budget"*. Hence the description order enforced since v3.0.0: essence with the discriminating nouns and the guard against the nearest neighbour inside the first 190 characters, then Ukrainian keywords, then EN triggers, then chains. Migrated commands count against the same budget.
- **Codex does not load `agents/*.md`** from a plugin (v3.0.0 pilot). **Its hooks ran on 2026-10-29** (0.153.2, measured: the SessionStart digest `GROW_PM_SESSION` is in the session's log) — **once the user had trusted them**. The September pilot saw none (inspection without a model run; openai/codex#17331); the difference is most likely the trust step, not a version: Codex keeps a hash per plugin hook (`[hooks.state."<plugin>@<marketplace>:hooks/hooks.json:<event>:…"] trusted_hash` in `~/.codex/config.toml`), and a freshly installed copy without one did not run its SessionStart in `codex exec`. Whether a changed `hooks.json` has to be trusted again is not measured. The PreToolUse write gate is not measured: by its matchers it would not fire on the tool names Codex listed (`apply_patch` for files; `mcp__codex_apps__<app>_<tool>` in lower case for connectors); the skill confirms itself in any case (§1). A hook command's `${CLAUDE_PLUGIN_ROOT}` is expanded by Codex — the SessionStart command that uses it ran.
- **Codex skips a command whose body contains `$1` or `$ARGUMENTS`** when migrating `commands/` into skills.
- **A marketplace entry needs a string `source` with a `./` prefix** (`"./"` for a plugin at the repository root, `"./subdir"` otherwise); Codex silently ignores the object form, and Claude Code rejects a bare `"."` (`plugins.0.source: Invalid input`). **Since v4.1.1 the entry points at the registry copy**, `"./.ai-registry/skills/<name>"`, not `"./"`: the marketplace that Claude desktop and Cowork install from imports the whole repository and refuses a plugin whose tree holds a second plugin manifest — with `"./"` it found the copy's and stayed at 4.0.1, the last release without a copy (reported 2026-10-30; not reproduced locally — `claude plugin validate` accepts both forms). Validator check 22 keeps the entry on the copy.
- **Codex resolves a bare `references/<file>.md` against the skill's own folder**, not the plugin root — the shared protocols are copied into the plugin cache but are not found from a skill without the resolution rule in `local-context-protocol.md`.
- **Codex CLI does not match a connector by name.** An `.mcp.json` entry with an empty `url` is opened as an HTTP transport and fails at every session start (`relative URL without a base`); in the CLI those connectors exist only through pattern detection (`integration-strategy.md` 1b). The Codex desktop app does match by name and shows them as connected.

## 8. How a release reaches each host (v4.12.1)

A release is merged on the canonical remote; from there each host takes it by its own route and at its own pace. Each line names its source, as in §7 — **measured** (2026-11-26, the six releases v4.9.1–v4.12.0, on Claude for Mac 8.9912.0, Claude Code 2.1.311 and 2.1.331, codex-cli 0.153.2) or **vendor**. `release-manager` Step 8 tells the user this table instead of "update the plugin", and `testing/release_reach.py` lists the copies on a machine with their versions.

| Host | Takes the release from | When | Where its copy lives |
|---|---|---|---|
| A claude.ai account that added the repository as a marketplace | the canonical remote's default branch | by itself after a pull request that bumps the plugin version is merged, with «Sync automatically» on — *vendor:* [Plugins](https://claude.com/docs/plugins/overview), [Manage plugins for your organization](https://support.claude.com/en/articles/13837433-manage-claude-cowork-plugins-for-your-organization). *Measured:* about 95 seconds after the merge, twice. Without that switch — «Check for updates» by hand (*vendor*, same page) | the account |
| Claude Code in a cloud session | the claude.ai account | when the session starts; a session keeps the version it started with (*measured:* a session started after the merge had the release, sessions started before it kept the previous version in their `GROW_PM_SESSION` digest) | `~/.claude/plugins/synced/<account>/<name>` |
| Claude desktop app — Cowork and the sessions it starts | the claude.ai account | a periodic sync, about hourly, then the next session (*measured:* the six releases arrived 5–58 minutes after their merge — `[RemotePluginManager] Refreshed 1 stale user-installed plugin(s) (remote_newer)` in the app's `main.log`) | `~/Library/Application Support/Claude/local-agent-mode-sessions/<user>/<org>/rpm/<plugin id>` |
| Claude Code in a terminal, plugins synced from the account | the claude.ai account | in the background each time Claude Code starts **while signed in** with that account; loaded on the next start or after `/reload-plugins` — *vendor:* [Install and manage plugins](https://code.claude.com/docs/en/plugins/install). *Measured* (one machine, 2026-11-26, Claude Code 2.1.332): a start synced the release about 20 seconds in, and wrote it into a **new folder** — the account folder's `manifest.json` names each plugin with an optional `generation` N, the folder loaded is `<name>~g<N>` (or `<name>` with no generation), and the folders of earlier generations stay beside it, here two of them, four releases old and older. An earlier start the same day did not sync within 25 minutes, and the two days without a sync before it are not explained | `~/.claude/plugins/synced/<account>/<name>` or `<name>~g<N>`; listed by `claude plugin list` as `<name>@synced` |
| Claude Code in a terminal, a marketplace added with `/plugin marketplace add` | that marketplace's repository | automatically only when the marketplace has auto-update on; otherwise `/plugin` → the marketplace → «Update marketplace», or `claude plugin update` — *vendor:* same page, «Keep plugins updated» | recorded in `~/.claude/plugins/installed_plugins.json` |
| Codex | the canonical remote | when Codex starts (§7) | `~/.codex/plugins/cache/<marketplace>/<name>/<version>` (*measured*) |
| A mirror remote, and a registry that reads it | the release machine's `git push <mirror> main --tags` | only when `release-manager` Step 7 runs on a machine that has the mirror remote; a release run elsewhere leaves it owed (Step 8.6) | the mirror |

What follows for a release:

- **«The version on this machine» is the copy of the host in use.** The desktop app and the terminal keep separate copies; a stale folder under `~/.claude/plugins/synced/` says nothing about what the app's sessions run. The `GROW_PM_SESSION` line of a session names the version that session loaded.
- **A session says when the machine holds another version** (since v4.12.1). The SessionStart digest ends with one line `plugin copies: …` when another copy of this plugin on the machine is at another version — read from the manifests in the folders of the table above by `scripts/plugin_copies.py`, within 0.5 s, with no network: the version, the host and the folder with its account and plugin ids as `*`. A **newer** copy means this host has not taken an update the machine already has: the line starts with ⚠ and the model says so once, at the end of its first answer — asked at a start and after `/clear`, not when the hook runs again on a resume, a fork or a compaction (the `source` field of the hook's input — *vendor:* [Hooks reference](https://code.claude.com/docs/en/hooks), «SessionStart input»). **Older** copies are listed and named only when the user asks about the plugin's version or an update. It never says which version is the newest anywhere else: that is the reach check's question.
- **A copy that stays behind after its host's delay is a finding about that host** — a sign-in to check, an old client — not about the release. A folder an earlier sync left beside the loaded one is not a copy: the reach check lists it as `leftover` and does not fail on it, and the digest's line leaves it out.
- **Only the mirror depends on a person.** Every other route above runs by itself once the release is merged.

