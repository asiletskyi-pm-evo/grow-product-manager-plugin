---
name: focus-advisor
version: 0.11.4
description: What to focus on today, this sprint or quarter — scans mail, calendar, Jira, metrics. Not sprint planning (sprint-planning), not analysis (product-analysis). UA — «на чому сфокусуватись», «ранковий бриф», «розбери мою пошту», «чи все ок з метриками», «де великі можливості». EN — "what should I focus on".
---

# Focus Advisor

> **Path rule.** A bare `references/<file>.md` in this file is read from this skill's own `references/` if the file exists there, otherwise from the **shared** `references/` at the plugin root. Resolve the root as `${PLUGIN_ROOT}`, else `${CLAUDE_PLUGIN_ROOT}`, else the directory that contains `skills/`, found by walking up from this folder (`references/host-profiles.md` §6). Never continue without a protocol named here.

The 4th height of the suite — **the PM's attention** above structure/quarter/sprint. Collects context signals, ranks them, recommends 1–3 focuses, and **chains execution to the right skill. The PM decides.** This skill never plans, analyzes, or writes work artifacts itself — doing so would break the suite invariant ("stay at your height, chain the rest").

## Prerequisites
- `references/local-context-protocol.md` — Step 0 + Planning (sprint anchor/cadence) + **Focus** section (sources, VIP senders, PM goals, cadence overrides — format in `references/focus-signals.md` §8).
- `references/focus-cadence.md` — cycle position + ritual calendar (deterministic core).
- `references/focus-signals.md` — signal registry, collectors, packet format, cache, mail/calendar detectors.
- `references/focus-scoring.md` — ranking, journal dedup, honesty rules.
- `references/jira-data-protocol.md` — Jira plumbing (per-key, no bulk JQL).
- `references/people-context-protocol.md` — manager-rhythms signal source (roster + cadences, read-only).
- `references/integration-strategy.md`, `references/data-policy.md`, `references/persistent-storage.md`, `references/vault-protocol.md`.

## Step T — Template Resolution
`artifact_type: focus`, `subtype: daily-brief | tactical-brief | strategy-memo` (by mode), `product_id`, `language`.

**Judgment footer (since v3.5.0).** The artifact closes with the altitude line from `templates/built-in/partial/judgment-footer-v1.md` (`references/template-protocol.md` T-5 step 3a; checked by `references/artifact-style-gate.md` Gate 4a) — the brief's last line, also in headless runs; since v3.7.0 the confidence line for the brief's lead focus sits directly above it (`references/judgment-points.md` §3, with its v3.8.0 caps; Gate 4c). Since v3.8.0 the brief's cited figures and facts carry evidence labels through T-5 step 3c (Gate 4b), with no question; a headless brief carries labels only, never a hand-back line.

## Modes

| Mode | Horizon | Status |
|------|---------|--------|
| `now` | today – this sprint | **v0.1** |
| `journal` | — | **v0.1** — review/close/snooze open focuses (see "Mode: journal") |
| `auto` | — | **v0.1** — detects horizon from phrasing/cycle |
| `tactics` | sprint – quarter | **v0.2** — 3–5 tactical candidates: roadmap drift, stale backlog, A/B decisions, capacity, team events |
| `strategy` | quarter – year | **v0.3 (this release)** — 2–4 strategic bets aligned to product goals/missions, with explicit "what we deliberately do NOT do" |
| `board` | — | **v0.3** — show the "PM Focus Board": inline in the conversation where the host has WIDGET; a live page (ARTIFACT) only on request, asked before every refresh; otherwise a static HTML file (Step 7b, since v0.10.0) |

## Headless contract (scheduled runs)

Invocation from a scheduled run (the host's SCHEDULE `local` — it reads the journal and the focus files on this machine; `references/native-surfaces.md` §1, §4): `focus-advisor mode={now|tactics|strategy} headless=true` (e.g. daily morning `now`, Monday `tactics`, first week of the quarter `strategy`). Rules: (1) skip all gates — **no side-effect actions at all** (no Jira/Gmail/Confluence writes, no publication or refresh of a hosted board or page, no auto-launching chained skills); (2) metrics health-check chain only if `Focus → Scheduled → healthcheck: on`; (3) output = brief in chat **and always as a file** (Step 7) with journal status `proposed`; chains render as "next steps" with ready-to-paste phrases; (4) collector cache is kept warm for the follow-up interactive session.

## Pipeline

### Step 0 — Local context
Per `local-context-protocol.md`: product, Planning (anchor/cadence), Focus section. Focus section missing → run once with safe defaults (mail/calendar on, 7-day window, default thresholds) and offer Focus setup via `plugin-configurator` at the end.

> **Judgment contract (Step 0j).** Per `references/local-context-protocol.md` Step 0j and `references/pm-mental-model.md`: note this run's
> judgment points (score, rank, verdict, priority, ship/kill, debate question) internally, with no output. A principle acts only through
> a step that implements it — until one exists here, this skill's questions, gates and output stay exactly as they are.

### Step 1 — Horizon + scope. Gate (skipped in headless)
Confirm horizon (auto-detect from phrasing/cycle position: "сьогодні/зараз" → now, "квартал/команда/беклог" → tactics, "рік/можливості/напрямки" → strategy; quarter boundary nudges toward strategy) and period. When neither the phrasing nor the quarter boundary decides, the horizon proposed for confirmation follows `role_defaults.planning_view` (since v3.6.0): `rollup` → strategy first, `slice` → now first, as before (`references/focus-role-defaults.md` §1). **Your prior (P2, since v3.7.0):** the same gate message also asks the P2 question of `references/judgment-points.md` §1–§2 — what the PM thinks matters most in this horizon — all its §2 rules apply (switch, known estimate, automated run, skip); the gate message is then plain text (the horizon to confirm and the prior, one reply), and a reply that only confirms the horizon counts as a skip; headless runs skip Step 1 and so never ask it.

### Step 2 — Collect signals
Per `focus-signals.md`, only the sources of the confirmed horizon. **now** (§3–4): cycle position, calendar (meetings needing prep), mail (live unanswered letters — two-stage filter), recent meetings' open action items, Jira tails. **tactics** (§6): quarterly roadmap plan-vs-actual and drift, backlog staleness (ICE age), features missing prerequisites ahead of next sprints, A/B tests awaiting decision, capacity and team-event signals. **strategy** (§7): product goals/missions (pinned source), NPS waves and love/hate themes, CJM/funnel trends (freshness-guarded), knowledge-library research signals, leadership-meeting mandates, white spaces in the PM's zones. Honor cache TTL. Fan out collectors via `subagent-delegation.md` when available; inline otherwise. Each collector returns signal packets only.

**Manager-rhythms signal (People-contour, read-only).** Derived from the team's person profiles (`references/people-context-protocol.md` roster — the team's people by `ctx entity --q-stdin --kind team --skill focus-advisor --slot team.members` (`<team>` on stdin, one per line — `references/search-protocol.md` §3a) since v3.19.0, `references/people-context-protocol.md` → Find a person) and their cadences — surfaces People-contour rituals that are due (energy/P&L-of-attention signals):
- **weekly:** goal reports read? 1-1s held this week? meeting follow-ups sent?
- **monthly:** every direct report "touched" with a 1-1 in the last month? (feeds `one-on-one` coverage)
- **quarterly:** goals reviewed / performance reviews due?
These become candidates just like cadence rituals; chains route to `one-on-one` (coverage), `product-reporter` (unread goal reports), `performance-review` (reviews due), `goal-setter` (goals stale). Read-only — focus-advisor never writes profiles.

### Step 3 — Cadence check
Per `focus-cadence.md`: due rituals (including recently missed ones) become high-priority candidates.

### Step 4 — Score and rank
Per `focus-scoring.md`: journal dedup → **now**: urgency+impact+unblock → 1–3 focuses; **tactics**: ICE + capacity realism + goal alignment (§4) → 3–5 candidates; **strategy**: goal/mission alignment × lever size × evidence strength (§5) → 2–4 bets. The rest goes to "також на радарі". Insufficient signals → say so honestly.

**Source priority (since v3.6.0).** In an interactive run, collectors run in the order of `role_defaults.sources_priority`, and a tie that the mode's ordering rules leave open goes to the signal whose source is listed earlier (`references/focus-role-defaults.md` §2). Scores, caps, the radar list and every question are unchanged; a headless run keeps the v3.5.0 order and ranking.

**"Choose one" final filter (daily / `now`).** After ranking the daily focuses, apply a final single-pick filter: if you could do only **one** thing today, which moves the goal most? Lead the brief with that one focus (the rest stay as "також на радарі"). Cuts the overloaded-PM's analysis paralysis — the daily brief has a clear #1, not a tie.

### Step 5 — Focus brief
For each focus: what, why now (signals with links), cost of delay (one sentence), suggested next step. When Step 1 recorded a prior, the "Your estimate vs mine" comparison follows the brief in the chat (since v3.7.0) — the ranking of Step 4 is not changed by it. Subtype by mode: `daily-brief` / `tactical-brief` / `strategy-memo`. Tactical brief adds: quarter position (sprints left, capacity used vs plan) and a "decisions waiting on you" section (A/B tests, approvals). Strategy memo structure: current state (facts with sources) → 2–4 bets (each: what, why — data-backed, expected metric effect, first steps) → **"what we deliberately do NOT do"** → data-hygiene preconditions → next 2 weeks. A strategy memo without exclusions is a wish list. Footer: degraded collectors, cache ages. Language — `user.language`.

**The inbox in the brief (since v3.21.0, `references/context-protocol.md` §5i).** In `now` mode, with a context store and SHELL: run `python3 "<plugin root>/scripts/ctx.py" inbox list`. Not empty → after the focuses a block «Скринька: N (термінових K)» with its numbered lines and **one** question — «прийняти всі / номери / відхилити номери / пізніше» — answered by `ctx inbox accept|reject <…> --code <the list's code>`; exit 4 «скринька змінилась» → list again and ask again. `headless=true`: the lines and the phrase `/grow-product-manager:context inbox` only — nothing is accepted; the run's own deltas are proposed as in any run (the inbox is a local store write, taken back by `ctx inbox reject`), the urgent ones asked about in the next interactive brief. Empty → no block.

**The weekly recheck (since v3.22.0, `references/context-protocol.md` §5l).** In `now` mode, with a context store and SHELL, when `ctx health` says the last «звірка з конекторами» is 7 days old or more (or never): before the inbox block, read the connectors **read-only** by `references/context-observe.md` §4 — the brief already holds most of them — write the observation file in the session's scratchpad and run `python3 "<plugin root>/scripts/ctx.py" validate --recheck --observed <file>`; then `ctx verify <ids>` for the records it printed as they should be, and delete the file. What it proposed shows up in the inbox block below. `headless=true` does the same (a local store write, nothing accepted). A connector that does not answer is just «не перевірено» — never a finding.

**Your corrections to a core (since v3.23.0, `references/context-protocol.md` §5n).** In `now` mode, with a context store and SHELL: a ✋ line of `ctx health` that begins `оверлей` (a held correction — the core may have fixed what you corrected — or an overlay file that cannot be read) goes into the brief as one line with `/grow-product-manager:context overlay`; nothing is asked or answered here. `headless=true`: the same line.

**Your vault's audit (since v4.0.0, `references/context-protocol.md` §5s).** In `now` mode, with a context store and SHELL: a line of `ctx health` that begins `аудит вейлта` (⚠ — fixable findings waiting, open `CONFLICT:` marks since v0.11.2, or no audit for a month or ever) or `регіони зламані` (✋) goes into the brief as one line with `/grow-product-manager:context audit`; the brief never runs the normaliser and never writes a note. `headless=true`: the same line.

### Step 6 — PM chooses. Gate (skipped in headless)
Per focus: **(a) chain** to the executing skill with prepared arguments; (b) create a task/reminder — a Jira task only through `task-creator`, whose Step 6a checks it against the tasks already there (`references/task-dupes-protocol.md`, since v4.28.0), never a create of this skill's own; (c) snooze with a date. Chain map:

| Recommendation | Chain |
|---|---|
| Sprint-boundary ritual due | sprint-planning `groom`/`plan`, product-reporter `sprint-review` |
| Important letter unanswered | reply draft (Gmail `create_draft` — gate) / task |
| Meeting tomorrow needs prep | product-analysis (slice) / design-bridge (deck) / talking points from transcripts |
| Metrics day / "чи все ок з метриками" | product-analysis + cjm-research health-check (verify source freshness first — `focus-signals.md` §5) |
| Open action items from meetings | meeting-processor |
| Feature blocking next sprint lacks requirements | requirements-creator |
| Stale backlog / blurred focuses | brainstorm-features / quarterly-planning `refresh` |
| A hypothesis bank signal — a revisit date reached, taken with no task, a research running long, shipped with no result, high ICE undecided (since v4.30.0) | hypothesis-bank (`status` — it names the action for each signal) |
| Roadmap drift beyond threshold | project-planning `replan` |
| A/B test waiting for a decision | experiment-tracker `readout` (it owns test state and chains onward to product-analysis for the readout, then decision-log) |
| Decision revisit-by date reached | decision-log (`revisit` — the decision said "re-examine by this date") |
| Team event ahead (perf review, onboarding, booking deadline) | task/reminder + product-reporter `member-review` where relevant |
| Strategic bet needs deeper evidence | product-research (competitive/market) / cjm-research / knowledge-library |
| Strategic bet accepted → needs a concept | write-concept, then quarterly-/project-planning to schedule |
| Goals/missions source stale or missing | knowledge-library (refresh pinned source) + Focus config update |
| Direct report not "touched" in > a month | one-on-one `coverage` |
| Goal reports unread / follow-ups unsent | product-reporter (goal-report) / meeting-processor |
| Performance reviews due this quarter | performance-review |
| PM overloaded with operations | delegation-coach |

### Step 7 — Save artifacts (mandatory, NOT optional)
Every artifact this skill produces is persisted to the user's local repository:
- brief → `~/.grow-pm/focus/briefs/YYYY-MM-DD-{mode}.md`;
- journal update → `~/.grow-pm/focus/focus-log.md` (proposed → chosen → done/snoozed);
- cache → `~/.grow-pm/focus/cache/` (packets only, no message bodies);
- Vault mirror after every write per `vault-protocol.md` (`type: focus-brief`; frontmatter per Vault Save step 5, so `altitude` and `evidence_classes` are derived from the brief's footer and labels — headless too, never asked), recovery pattern as in knowledge-library (if `~/.grow-pm/focus/` is empty — restore from Vault);
- artifacts produced by chained skills (slices, decks, plans) are saved by those skills' own Step V — focus-advisor links them in the brief and journal.

## Mode: journal — close the loop on what was already chosen

The brief modes (`now`/`tactics`/`strategy`) run the Step 0–7 pipeline above. `journal` does **not**: it neither collects signals nor ranks anything — it settles the focuses already in the log. (Until v2.1.0 this mode was listed with no workflow and no output, and referenced "streaks", a word that appeared nowhere else in the plugin.)

1. **Step 0** (local context), then read `~/.grow-pm/focus/focus-log.md`.
2. Show every focus **not** in a terminal state, grouped: `chosen` (in progress, with days-since), then `proposed` carryovers, then `snoozed` whose date has passed. Terminal states (`done`, and `snoozed` still in the future) are not shown — this is a working list, not a report.
3. Per focus, offer via `AskUserQuestion`: **done** (closed — optionally record the outcome in one line) · **snooze** (until a date — the 3+ snooze note from `focus-scoring.md` §2 applies) · **drop** (no longer relevant — recorded as `done` with reason "no longer relevant", not deleted) · **keep** (stays as-is).
4. **Gate**, then write the transitions to the journal (append, never rewrite history). Refresh the board if one exists (Step 7b — a live page only after its question).
5. Output: a one-line summary of what moved ("2 closed, 1 snoozed to Aug 4, 1 still open since Jul 6") plus, if a focus has been `chosen` for more than 2 cycles, the honest nudge — finish it, delegate it, or close it deliberately.

Nothing is auto-closed. A focus the PM never revisits stays open and keeps appearing — that visibility is the point.

### Step 7b — Live "PM Focus Board" (mode `board`, or offered after any brief)
A persistent one-glance panel of the PM's attention. Contract:
- **Content sections:** current focuses (from the latest brief, with status from journal), due cadence rituals, signal freshness per collector, "також на радарі" backlog, chain shortcuts (ready-to-paste phrases).
- **Where it shows (since v0.10.0, `references/native-surfaces.md` §2).** Mark WIDGET and ARTIFACT in Step 0-host.
  1. **WIDGET → inline, by default.** The board is drawn in the conversation from the journal and the latest brief. Nothing leaves the session, so there is no question. The static `~/.grow-pm/focus/board.html` is written as well — the inline board shows, the file keeps it (and is all a host that showed nothing leaves).
  2. **ARTIFACT (`typed`) → a live page, only when the PM asks for one** («зроби живий борд») **or one already exists** — its record in `~/.grow-pm/focus/board.yaml` → `published`, kind `dashboard`, level `typed` (since v0.11.0, `references/artifact-publishing.md` §5: `publications.py find` / `record --note` on that file; a board an earlier version kept under `artifact_id` is read as that record). Every number on it carries its source and date (§9 there). Its dynamic parts re-query the connectors on open (calendar events, Jira per-key statuses); local-only data (journal, briefs) is **baked in at render time**, because a page cannot read local files. That makes every refresh a publication of internal data: ask the question of `native-surfaces.md` §3 **before every create and every refresh**, naming who can open it — «Оновити живий борд у твоєму акаунті (внутрішні дані: фокуси, журнал, події календаря, статуси Jira)? Бачиш лише ти» — or, once it has been shared — or when you cannot know — «… Бачиш ти і ті, з ким ти вже поділився». On «так» publish it as the next version of the same page and record it (§6), never a new one; a board that is gone → «створити новий?», the old id to `replaced`; on «ні» show it inline (or as the file) this run. **The live page never carries the manager-rhythms signal** (Step 2 — it is derived from person profiles, which never go to a hosted surface): those candidates stay in the inline board and the brief. A headless run never refreshes it and ends with the §4 line («Новий бриф від <дата> — оновити живий борд можна в наступному прогоні»).
  3. **No live page → inline.** When nobody asked for a live page and none exists, the board is shown inline (point 1) — or, without WIDGET, as the static `~/.grow-pm/focus/board.html`, linked in the brief, with the one line of `native-surfaces.md` §5.
- Board is a **view**, not a store: journal stays the source of truth; no actions execute from the board beyond ready-to-paste phrases.

## Quality Standards
- Recommend and chain — never execute another skill's work inline; never launch chained skills without an explicit PM "go". In headless runs — no chained launches at all, with a single exception: the metrics health-check chain when `Focus → Scheduled → healthcheck: on` (see "Headless contract (scheduled runs)" above).
- Every focus is verifiable: signal links always present; no invented urgency; "insufficient signals" is a legitimate brief.
- Mail: read-only screening; only live letters from humans become signals; bodies never leave the mailbox or enter the cache (`data-policy.md`); any write (reply draft) — gate.
- Jira: per-key reads only (`jira-data-protocol.md`).
- Step 7 persistence is mandatory in every mode, including headless.
- Demarcation: team's sprint focuses belong to sprint-planning; this skill owns the PM's personal attention.

## Additional Resources
`references/focus-cadence.md`, `references/focus-signals.md`, `references/focus-scoring.md`, `references/jira-data-protocol.md`, `references/integration-strategy.md`, `references/data-policy.md`, `references/persistent-storage.md`, `references/vault-protocol.md`, `references/subagent-delegation.md`, `references/self-improvement.md`; skill-local `references/focus-role-defaults.md` (horizon proposal and source priority by role defaults).

**End of run — the inbox (since v3.21.0).** What this run learned about the user's context (a record of their store, never a person's profile or a note) goes to the inbox as deltas — urgent ones asked at once in one question, the rest one line `У скриньці +N`: `references/context-protocol.md` §5i.

## Routing

The `description` above is short on purpose: a host with many skills shows only part of the skill listing, or skill names alone (`references/host-profiles.md` §7). The full set of phrases and boundaries that route here, as the description carried them up to v3.10.0:

> What to focus on today, this sprint or quarter — scans mail, calendar, Jira, metrics; recommends and chains. Not sprint planning (sprint-planning), not analysis (product-analysis). UA — «на чому сфокусуватись», «ранковий бриф», «розбери мою пошту й календар», «чи все ок з метриками». EN — "what should I focus on", "daily focus", "tactical focus", "strategic focus", "morning brief", "show focus board". Also UA — «що мені робити сьогодні», «фокус дня/тижня/кварталу», «на чому фокусуватись у кварталі», «до яких зустрічей готуватись», «де великі можливості для продукту», «куди фокусувати команду». Also for scheduled/headless briefs. Do NOT use to build roadmaps (quarterly-/project-planning).
