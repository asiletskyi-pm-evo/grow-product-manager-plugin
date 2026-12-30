---
name: experiment-tracker
version: 0.7.0
description: Experiment registry — proposed → specced → running → readout → decided, with stale-test reminders. Not analyzing results (product-analysis), not the A/B spec (requirements-creator). UA — «які тести зараз біжать», «зафіксуй запуск тесту», «завислі тести».
---

# Experiment Tracker

> **Path rule.** A bare `references/<file>.md` in this file is read from this skill's own `references/` if the file exists there, otherwise from the **shared** `references/` at the plugin root. Resolve the root as `${PLUGIN_ROOT}`, else `${CLAUDE_PLUGIN_ROOT}`, else the directory that contains `skills/`, found by walking up from this folder (`references/host-profiles.md` §6). Never continue without a protocol named here.

Closes the loop the pipeline used to drop after the A/B spec was written: hypothesis → spec → **launch → running → readout → decision**. The skill owns experiment *state*, not analysis — every verdict comes from `product-analysis` (with its Data Integrity Gate), every decision is the PM's and gets recorded via `decision-log`.

## Prerequisites
- `references/local-context-protocol.md` — Step 0. Context used: `product.ab_test_dashboards`, `product.jira_project_key`, `user.language`.
- `references/persistent-storage.md` — registry lives in `~/.grow-pm/experiments/`.
- `references/vault-protocol.md` + `references/vault-schema.md` — hypothesis lifecycle updates and mirror sync.
- `references/data-policy.md` — experiment metrics are internal data.
- `references/roi-frameworks.md` — optional cost-of-test / decision ROI (ROAIP).
- `references/goal-frameworks.md` — optional Tell-and-Sell commitment status.

## Experiment lifecycle

`proposed → specced → running → awaiting-readout → decided (rollout | rollout-with-caveats | iterate | extend | rollback)`

State transitions are recorded with dates; nothing moves backward silently — corrections are logged as new transitions.

## Registry (Step R — always first after Step 0)

Source of truth: `~/.grow-pm/experiments/registry.yaml`. Create on first run:

```yaml
schema_version: 1.0.0
experiments:
  - id: exp-{slug}-{yyyymmdd}
    title: ""
    product: ""
    status: proposed          # lifecycle above
    hypothesis_ref: ""        # vault wikilink or free text
    spec_ref: ""              # Confluence URL of the A/B spec (requirements-creator)
    flag: ""                  # feature flag = test name (Jira FLAG field)
    platforms: []
    traffic_split: ""
    dashboards: []            # from product.ab_test_dashboards or per-test
    start_date: null
    planned_end: null
    readout_ref: ""           # vault link / Confluence URL of the product-analysis readout
    readout_signoff: null     # optional {by, date}: who signed off the readout (since v3.6.0)
    prediction: null          # optional {by, date, text}: the PM's prediction (since v3.7.0) — written by readout step 1a or when the user states one; never asked at register or start; an estimate, never an evidence input
    verdict: null             # winner | loser | inconclusive (from readout only)
    decision: null            # rollout | rollout-with-caveats | iterate | extend | rollback
    decision_ref: ""          # decision-log record link
    # Economics & commitment (optional — references/roi-frameworks.md, references/goal-frameworks.md)
    cost: null                # cost of running the test (hours × rate, or $)
    roi: null                 # ROI / annual % return of the decision (ROAIP)
    commitment: ""            # Tell and Sell: who committed to the decision, and how
    history: []               # {date, from, to, note}
```

**After every registry write:** mirror to vault `_System/experiments-registry.yaml` per `vault-protocol.md` (VM-1..VM-3). If vault_level == L0 — registry works standalone, mirror skips silently.

## Modes

| Mode | Trigger examples | What it does |
|------|-----------------|--------------|
| `status` (default) | "які тести біжать", "experiment status" | Board of all experiments grouped by lifecycle state + stale flags |
| `register` | "заведи експеримент" | New entry from a hypothesis (vault link or text) + optional spec link |
| `start` | "зафіксуй запуск тесту" | Record launch: flag, platforms, split, dates, dashboards |
| `readout` | "тест закінчився, зроби readout" | Chain to product-analysis A/B mode; record verdict |
| `decide` | "фіксуємо рішення по тесту" | Record the PM's decision; chain to decision-log |
| `stale` | "нагадай про завислі тести" | Only the stale list (also the headless payload) |

## Pipeline

### Step 0 — Local context
Per `local-context-protocol.md`. Then **Step R** — load/create the registry.

> **Judgment contract (Step 0j).** Per `references/local-context-protocol.md` Step 0j and `references/pm-mental-model.md`: note this run's
> judgment points (score, rank, verdict, priority, ship/kill, debate question) internally, with no output. A principle acts only through
> a step that implements it — until one exists here, this skill's questions, gates and output stay exactly as they are.

### Mode: status
1. Read registry; if vault_level > L0 — cross-check `Hypotheses/` artifacts with `status: proposed|testing` that are missing from the registry → offer to import.
2. Render the board: one table per lifecycle state (id, title, flag, platforms, key dates, days in state).
3. **Stale detection** (always appended; thresholds overridable via `experiments.stale.*`):
   - `running` past `planned_end` → "⏰ overdue by N days — extend or readout?"
   - `awaiting-readout` **and `verdict == null`** > `readout_pending_days` (default 3) → "📊 readout pending N days"
   - `awaiting-readout` **and `verdict != null`** > `readout_pending_days` → "🧑‍⚖️ verdict recorded, awaiting your decision for N days"
   - `proposed` with ICE ≥ `idle_high_ice_min` (default 8) older than `idle_high_ice_days` (default 30) → "💤 high-ICE hypothesis idle"
   - `decided: extend` without a new `planned_end` → "❓ extension not scheduled"

> `awaiting-readout` spans two situations — the readout has not been produced, and the readout exists but the PM has not decided (Mode: decide). The `verdict` field is what separates them; without that qualifier the detector nagged "readout pending" at experiments whose readout was already recorded.
4. Offer per-item actions (start / readout / decide / archive).

### Mode: register
1. Input: hypothesis (vault `[[Hypotheses/…]]` link, brainstorm-features output, a hypothesis-bank id, or free text) + optional A/B spec URL. A bank id (since v4.30.0) is kept in `hypothesis_ref` as given, and the entry's id goes back to `hypothesis-bank` as that hypothesis's `experiment` (`references/hypothesis-bank-protocol.md` §8); when the product keeps a bank and the input names no hypothesis of it, offer once to add it there (intake) — a «ні» changes nothing here.
2. Create entry (`status: proposed`, or `specced` if spec_ref given). **Gate: show the entry before saving.**
3. If no spec exists → offer chaining to `requirements-creator` (A/B test spec).

### Mode: start
1. Pick the experiment (from registry, or register on the fly).
2. Collect: `flag` (offer lookup from Jira FLAG field via `jira_project_key` when available), platforms, traffic split, `start_date` (default today), `planned_end` (from spec duration or ask), dashboards (prefill from `product.ab_test_dashboards`).
3. **Gate**, then write: `status: running`, history entry. If vault hypothesis linked → update its frontmatter `hypothesis_status: testing` per `vault-protocol.md` → Hypothesis Lifecycle Updates.
4. Offer a scheduled stale-check (see Headless below) if none exists yet.

### Mode: readout
1. Pick the running/overdue experiment.
1a. **Prediction first (P2, since v3.7.0).** Before the chain, ask the P2 question of `references/judgment-points.md` §1–§2 unless the entry already has a `prediction` (all its §2 rules apply (switch, known estimate, automated run, skip)). An answer, or an estimate the user already gave in the request, is written to `prediction: {by, date, text}` with the step-3 write; it travels to product-analysis as `pm_estimate` (or `skipped` / `off`), so the readout compares it with the verdict and never asks again.
2. **Chain to `product-analysis` → A/B Test Results mode**, passing: flag/test name, dashboards, start/end dates, platforms, traffic split, spec link, `pm_estimate`. product-analysis runs its own Data Integrity Gate and returns the verdict.
2a. **Gate emphasis (since v3.6.0).** When `role_defaults.gate_emphasis` holds `srm-exposure-peeking` or `ci-vs-point`, those tokens travel in the readout payload too, and the readout adds their ⚠️ caveat lines (`references/data-integrity-protocol.md` → Gate emphasis). Nothing is asked; the verdict rules stay the same.
3. Record `verdict` + `readout_ref`; the experiment stays in `awaiting-readout` until the PM decides (Mode: decide) — with `verdict` now set, stale detection reports it as "awaiting your decision", not "readout pending". The linked hypothesis artifact's status is updated by product-analysis' own Vault Save (winner → validated, loser → rejected, inconclusive → stays `testing`, per `vault-protocol.md` → Hypothesis Lifecycle).
4. Never compute or adjust the verdict here — the tracker records what product-analysis concluded, including "inconclusive".
5. **Sign-off (optional, since v3.6.0).** When the user says who signed off the readout — now or in a later run — record `readout_signoff: {by, date}` (date defaults to today) through the usual gated write. It is never asked for, adds no lifecycle state, and its absence changes no stale flag.

### Mode: decide
1. Pick an experiment with a recorded verdict.
2. Ask the PM's decision: rollout / rollout-with-caveats (name the caveats) / iterate (what changes) / extend (new planned_end) / rollback (why).
2b. **Economics & commitment (optional):** capture the test **cost** and the decision's **ROI / annual return** (`references/roi-frameworks.md`), and the **commitment** status (`references/goal-frameworks.md` → Tell and Sell: who committed and how). These flow into the decision-log record.
3. **Gate**, then write `decision`, `status: decided`, `cost`/`roi`/`commitment` if provided, history.
4. **Chain to `decision-log`** with full context (experiment, verdict, options considered, decision, rationale; since v3.7.0 also `owner` — the PM deciding — the options the PM named and did not choose with the reason given (left out when not given), the `prediction` for the record's Context, and as `base_rate` the registry's win rate: winners / other experiments with a verdict (this one excluded), with n, when n ≥ 5 — `references/judgment-points.md` §4) — the ADR record link comes back into `decision_ref`.
4a. **Evidence classes (since v3.8.0).** The payload also carries `evidence_classes` (`references/judgment-points.md` §4): the classes the product-analysis readout's labels carry (its vault `evidence_classes` when saved since v3.8.0) — `measured` when it read the dashboard or the raw rows of an uploaded CSV itself, `reported` for results the PM pasted or a prepared report or screenshot the PM handed over — plus `measured` when step 4 passes a `base_rate` (a count from the registry), and `assumed` / `simulated` when the PM's stated rationale rests on such an input; never inferred, never asked, left out when none is stated. The board, the stale list and the registry entry carry no labels.
5. Follow-ups: rollout → offer `task-creator` (cleanup/rollout tasks, «Випилити прапор …» convention); iterate → offer `brainstorm-features`/`requirements-creator`; extend → update planned_end.
6. **Back to the bank (since v4.30.0).** When `hypothesis_ref` is a hypothesis-bank id, hand the verdict, the decision and `decision_ref` to `hypothesis-bank` as that hypothesis's `result` — one line, written there with its own gate. A rollback or a lost test puts the hypothesis on the bank's next decision session; the tracker never sets a bank status (`references/hypothesis-bank-protocol.md` §8).

### Step V — Vault Save
Registry mirror after every write (see above). No separate artifact — experiments live as registry entries + linked `hypothesis`/`ab-test-results`/`decision` artifacts owned by their source skills.

## Headless (scheduled stale-check)
Contract for scheduled runs (analogous to focus-advisor): `mode=stale headless=true` → no questions; output = compact stale list with per-item recommended action, or "all experiments healthy". Offer creating the schedule (weekly, Monday) during `start` mode — a recurring run where the host has SCHEDULE `local`, otherwise one line on where to create it (`references/native-surfaces.md` §4–§5).

## Quality Standards
- The tracker never declares winners — verdicts only via product-analysis readout (Gate included).
- Every state transition carries a date and lands in `history`; the PM decides, the tracker records.
- Registry writes are gated (show before save) and always mirrored to vault when configured.
- Stale thresholds are defaults — override via a `Experiments` section in local-context if present.
- Language — `user.language`.

## Skill Chaining
← `brainstorm-features` (Step 7: top hypotheses → `proposed`) · ← `requirements-creator` (Step 7: A/B spec → `specced`) · ← `focus-advisor` ("A/B test waiting for a decision" routes here, not straight to product-analysis) · ← `hypothesis-bank` (since 0.7.0: a taken hypothesis that is tested first → `register` with its bank id) · → `hypothesis-bank` (`decide`: the result back to the bank) · ← `cjm-research` (mode `journey`, since 0.6.3: a test of a solution on the journey map — its registry id goes into the map's `experiment` row, `references/journey-protocol.md` §3) · → `product-analysis` A/B mode (readout) · → `decision-log` (decide) · → `task-creator` (rollout/cleanup tasks) · → `product-reporter` (flags report cross-check) · → a scheduled run (SCHEDULE `local`, weekly stale-check).

**End of run — the inbox (since v3.21.0).** What this run learned about the user's context (a record of their store, never a person's profile or a note) goes to the inbox as deltas — urgent ones asked at once in one question, the rest one line `У скриньці +N`: `references/context-protocol.md` §5i.

## Routing

The `description` above is short on purpose: a host with many skills shows only part of the skill listing, or skill names alone (`references/host-profiles.md` §7). The full set of phrases and boundaries that route here, as the description carried them up to v3.10.0:

> Experiment registry — proposed → specced → running → readout → decided, with stale-test reminders. Not analyzing results (product-analysis), not the A/B spec (requirements-creator). UA — «які тести зараз біжать», «заведи експеримент», «зафіксуй запуск тесту», «завислі тести». EN — "what experiments are running", "experiment status", "register an experiment", "log the test launch", "which tests await a decision", "remind me about stale tests". Also UA — «статус експериментів», «які тести чекають рішення». Tracks state and chains to product-analysis, requirements-creator and brainstorm-features.
