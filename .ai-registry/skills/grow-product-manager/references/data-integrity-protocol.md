# Data Integrity Protocol

Universal gate for analytical skills in the Grow PM plugin. Referenced by `cjm-research` (Step 3.5), `product-analysis` (Step 1.5), `product-research` (Step 1.5), and `feedback-triage` (Steps 2 and 4). Since v3.8.0 its Gate Check 6 implements three principles of `pm-mental-model.md` — P1 provenance, P7 synthetic users are rehearsal, P10 hand back at the frontier — with the evidence classes of its §4 (sub-steps: cjm-research 3.5.g, product-analysis 1.5.g, product-research 1.5.g, feedback-triage Step 4); `brainstorm-features` consumes the classes through the debate evidence pack.

> **Dependencies**: Also read `data-policy.md` (confidentiality), `integration-strategy.md` (MCP fallback chain), and skill-specific protocols before any data operation.

---

## Why this exists

> "Users may make wrong business decisions."

Every number / benchmark / claim in a final report is a potential business decision (priority, budget, timeline, strategy). Verification is a baseline requirement, not optional. This protocol exists to systematically prevent four failure patterns that have caused cascading errors in past CJM research.

## Root-cause patterns (from May 2026 incident)

A single CJM research project produced four progressive errors, each propagated into 5+ derived artifacts before user-side detection. All four share the same root cause class: **uncritical citation of raw data points without period verification, multi-source cross-validation, or context annotation**.

| # | Pattern | Example | Impact |
|---|---------|---------|--------|
| 1 | Incomplete-period extrapolation | Tableau monthly extract on day 7 of month treated as full month → "-77% PoP" | False anomaly investigation, false hypotheses generated |
| 2 | Holiday-week zriz cited as YoY trend | Week 1 (Jan 1-7) deviation cited as full-year trend | False urgency framing, wrong-priority recommendations |
| 3 | Derived claims propagate uncritically | "3.4× faster degradation" propagated to 5+ artifacts before verification | Stakeholders receive false project framing |
| 4 | Missing inline period annotation | "CR 0.99%" cited without period context | Numbers lose meaning when copied (Slack, slides) |

## The 6 Universal Gate Checks

This protocol is implemented as a gate step in each analytical skill. The gate is **MANDATORY** before any output that cites data.

### Gate Check 1: Period/Context Completeness

For internal data (Tableau, CSV, A/B test reports, dashboard screenshots):
- **Verify extract date** vs last data point in the timeseries
- Detect incomplete period: if `last_point_date + period_length > extract_date`, the last point is incomplete
- **Action**: normalize (raw × full_days / actual_days) OR exclude from analysis OR wait for end-of-period

For external data (web research, market reports, competitor data, Baymard guidelines):
- **Verify publication date** / data collection date
- Apply recency thresholds per data type:

| Data type | Recency threshold |
|-----------|-------------------|
| E-commerce CR / AOV benchmarks | ≤ 2 years |
| UX best practices, fundamental research | ≤ 5 years (stable patterns OK longer) |
| Market trends, sizing | ≤ 1 year |
| Competitor pricing, UX details | ≤ 6 months |
| Technology stacks, platform changes | ≤ 6 months |

### Gate Check 2: Seasonal/Cultural Screening

For internal data — detect anomaly weeks/months that overlap with holiday windows:

Build the window list for the market in `local-context.md` → `product.primary_market` (unset → ask the user once, and offer to record it via `plugin-configurator`), and treat the table below as the worked example of what one market's list looks like — the plugin ships no calendar for any other market, so for a different market assemble the equivalent windows (national holidays, gifting peaks, local promo weeks) before screening.

**Worked example — UA market** (apply only when `product.primary_market` is UA):
| Window | Effect |
|--------|--------|
| Week 1 (Jan 1-7) | Heavy holiday effect, low purchase activity |
| Mar 7-8 | Gift-purchase spike |
| Easter ± 1 week (variable date) | Seasonal shift |
| May 1-3 | Holiday effect |
| BF week (4th Thursday of November) | Promotional spike |
| Dec 22-31 | Pre-New Year spike, then drop |

**Global windows (for cross-locale products):**
- Chinese New Year (variable date)
- Diwali (variable date, India)
- Ramadan (variable date)
- US Thanksgiving / Black Friday / Cyber Monday
- Boxing Day (UK/Commonwealth)

**Action when anomaly week aligns with holiday window:**
- ⚠️ FLAG: "Holiday-affected period — interpretation is week-specific, not a trend"
- Search for sustained pattern in non-holiday weeks for cross-confirmation
- For post-release / A/B test: check if test period overlapped holidays → if yes, extrapolation is risky

For external data — verify geographic/cultural relevance:

Relevance is judged against **your** market (`local-context.md` → `product.primary_market`) and **your** competitor list — the plugin ships neither, so resolve the tiers below from the config before using a benchmark:

| Tier | What belongs here | How to use the number |
|------|-------------------|------------------------|
| ✅ Domestic | players in your primary market (`product.competitors`) | direct fit — usable as-is |
| ✅ Regional comparable | neighbouring markets of similar maturity and purchasing power | usable with a stated caveat |
| ⚠️ Global platform | worldwide marketplaces present in many markets | adapt: traffic mix and assortment differ |
| ⚠️ Mature Western market | leaders in high-maturity markets | UX patterns transfer; CR/AOV/retention do not |
| ❌ Heavily local elsewhere | a leader in one foreign market with no presence in yours | do not use as-is |

When a source falls outside the domestic tier, the caveat travels with the number into the artifact (Gate Check 4), e.g. `(global platform benchmark, adapted)`.

### Gate Check 3: Multi-Source Cross-Validation

**Critical metrics** (CR, GMV, Order, Revenue, Retention, Conversion, or any number that will appear in a final report):
- Require **≥ 2 independent sources**
- Acceptable variance: ≤ 15% between sources (accounts for AOV differences, attribution model differences)
- Variance > 15% → ⚠️ FLAG, resolve before reporting

**Before comparing two values (since v4.16.0).** Compare like with like: the same period and the same **basis** — what the number is counted on (sessions or visitors, orders or items, gross or net). Two values on different bases are two facts, not a variance: report each with its basis. A value whose `valid_to` has passed was replaced, not contradicted: it is history («було 3,1% до 2026-09-15»), never a second source. In a card these are frontmatter fields (`<field>_basis`, `<field>_valid_from`, `<field>_valid_to` — `vault-schema.md` → Knowledge marks); `ctx entity` and `ctx audit` compare only what shares attribute, period and basis.

**A variance you cannot resolve is recorded, not picked (since v4.16.0).** When the sources stay apart after the check, the note keeps a line `CONFLICT: <value A> [<source>|<as of>] vs <value B> [<source>|<as of>] — <what would settle it>` (`vault-schema.md` → Knowledge marks). The report states both values; the PM decides which holds, and the line is replaced by that decision with its source. `ctx audit` counts the notes that still keep one; `ctx search` marks their sections `суперечність`.

**Source examples:**

For product-analysis / cjm-research:
- 2 different Tableau workbooks
- Tableau + an internal live-metrics query
- Tableau + GA Acquisition
- Tableau + A/B test dashboard
- CSV/uploaded report + Tableau dashboard cross-check

For product-research:
- Knowledge Library + web search
- Baymard + Confluence internal experiment
- 2 different competitor sources (their PR + 3rd-party analysis)
- Web search across ≥2 different domains (avoid 2 articles from the same site)
- User research: ≥2 real-user segments with the same finding (the number of real users stated); `simulated` input (Gate Check 6) is never a cross-validation source

**Special case — extreme values:**

If any of the following triggers, **auto-promote to ≥3 sources + deep verification**:
- Drop > 25% (negative anomaly)
- Lift > 50% (positive anomaly)
- Sensational claims: "10× growth", "+200% improvement", "#1 in industry", "only player"
- Methodology change suspicion (attribution change, tracking change, dashboard rebuild)

Deep verification adds:
- Methodology change check (read DT-* / DATA-* tickets, Jira release notes for the period)
- Reference week analysis (full YoY table, not single cell)
- Original primary source check (avoid second-hand reporting)
- Date of publication verification

### Gate Check 4: Period/Context Definition Lock + Inline Annotation

**Inline annotation is MANDATORY** for every cited metric in:
- TL;DR / Executive Summary
- Tables
- Bullets
- Charts
- Presentations
- Stakeholder reports
- Slack/chat replies that include numbers

Methodology section at the top is **not sufficient** — readers copy individual numbers into Slack, slides, follow-up docs without surrounding context.

**Annotation convention:**

| Metric type | Inline format |
|-------------|---------------|
| Rolling timeframe | `(12mo rolling, DD.MM.YYYY → DD.MM.YYYY)` |
| Point-in-time snapshot | `(snapshot DD.MM.YYYY)` |
| YoY / PoP comparison | `(YoY, period A vs period B)` |
| Normalized period | `(normalized to N days from K-day extract)` |
| Pilot / A/B test | `(pilot Q1 YYYY, on P% audience, duration D days)` |
| External benchmark | `(Source name, YYYY, geography)` |
| Competitor data | `(Competitor name, YYYY snapshot, source URL)` |

### Gate Check 5: Source Type Marker

Every cited number / claim in the Sources section is marked with type:

**Internal sources:**
- `tableau-mcp` — Tableau retrieved via MCP connector
- `tableau-web` — Tableau retrieved via browser fallback
- `internal-live` — internal live-metrics tool query
- `ga-snapshot` — Google Analytics snapshot
- `csv-upload` — User-uploaded CSV file
- `screenshot-user` — User-provided screenshot
- `confluence-internal` — Internal Confluence page
- `jira-internal` — Internal Jira tickets

**External sources:**
- `baymard-premium` — Baymard Premium UX-Query / guidelines
- `web-search` — General web search
- `kb-source` — Knowledge Library source (include trust score)
- `competitor-website` — Direct from competitor's site
- `user-research` — User research synthesis (interviews, surveys)
- `deep-research-llm` — ChatGPT/Gemini Deep Research (cross-checked)
- `deep-research-host` — the host's built-in research pass, run in the session (RESEARCH, `native-surfaces.md`, since v4.1.0) — each claim cites the source it returned
- `landscape:<slug>` — a fact from the product-landscape registry record `<slug>`

**Skill-declared markers** (already used by the skills that read these inputs): `walkthrough-local` (a flow-walkthrough evidence pack), `pdf-upload` (a user-uploaded PDF report), `user-text` (numbers or statements the user typed or pasted into the chat).

This audit trail enables users to verify which retrieval method produced each datapoint. The marker is also the input of Gate Check 6: Gate Check 5 records **how a datum was retrieved**, Gate Check 6 **how the claim is known**.

### Gate Check 6: Evidence Class & Frontier (since v3.8.0)

Runs after the status is computed (Implementation order step 8), on every cited number, quote and claim. It assigns a class, keeps synthetic input out of findings, and hands a claim back when the data cannot support it. It **never changes a status, never blocks, never halts and never asks a question**. The classes and the label grammar are `pm-mental-model.md` §4.

**6a — Class from the marker.** The Gate Check 5 marker decides the class, read together with what the input is (a dashboard vs a product screen, raw rows vs a prepared report); a skill's wish or a reader's trust never does.

| Marker / input | Class |
|---|---|
| `tableau-mcp`, `tableau-web`, `internal-live`, `ga-snapshot` — data the skill fetched itself; `csv-upload` of raw rows the skill computes on — status ✅ or ⚠️ (❌ is not cited) | `measured` |
| A count the skill computed itself from a system of record for a stated period (Jira through `jira-data-protocol.md`, the experiment registry, feedback items after their intake step) | `measured` |
| `walkthrough-local`, a session recording, a usability observation, a `screenshot-user` of the product's own UI | `observed` |
| `user-text` (figures or statements the user typed or pasted — even after Gate Checks 1–5), a prepared report the user hands over (`pdf-upload`, a `screenshot-user` of a dashboard or report), `confluence-internal`, `jira-internal` ticket content, verbatim `user-research` | `reported` (with who) |
| A figure the user gives as recalled or unchecked ("from memory", «здається», «приблизно») with no source to check | `[assumed — <who>, from memory]` |
| `baymard-premium`, `web-search`, `competitor-website` | `external` |
| `kb-source` | the class the knowledge-library source type (and its `model-generated` tag) maps to (knowledge-library) |
| `landscape:<slug>` | the class of the record's cited source (a store or web page → `external`); scan and bookmark provenance is never cited as evidence |
| `deep-research-llm`, `deep-research-host` | the class of the source the claim traces to; untraceable → `simulated` |
| Persona, synthetic-user or scenario output; model-written "user" answers | `simulated` |
| A figure a skill read itself without its data gate (no Gate Checks 1–5 in that skill) | `reported (<source> · not gate-checked)` |
| A Figma or other design file, or a prototype | `reported` (file, frame) — it describes intended UI, never `observed` user behaviour; a claim that users want or validate it on the design alone is `assumed`; real users' reactions in a prototype session are `observed` / `reported` with the session |
| User text that cites a named third-party source | that source's class, with "via <who>"; unnamed → `reported (<who>)` |
| A claim from an earlier plugin artifact | the label it carries; an unlabelled one (saved before v3.8.0) → the class of the source it cites, else `reported` (the artifact); `measured` only after re-verification through the current gate |
| No resolvable source | `assumed` |

- **Synthesis keeps the class of what it synthesises.** A cluster, theme or summary of real items keeps their class; an AI summary of an identifiable real ticket is `reported` (and never quoted as verbatim).
- **Real-user source.** Only a `reported` statement of an end user or customer with its source, or `observed` user behaviour, counts as a real-user source (6b, 6c). A PM's or stakeholder's statement is `reported (<who>)` and does not count; an opinion used as the basis of a decision is `assumed` (the `hippo-check` token adds the senior-opinion check).
- **Uploads and pasted input of unclear origin** are never asked about. They are `simulated` only on an explicit marker — a "generated by" line, a synthetic-user tool export, the user saying so, or persona answers written as interview output; otherwise they take the class of what they contain (a persona document is `reported (document)`, its unsourced claims are `assumed`, and a quote it gives its persona is the document's wording — `reported (document)`, never quoted as a user). An interactive run prints one notice line only when it classifies input as `simulated`.

**6b — Visibility (P7).** `simulated` content never appears in a findings or evidence section, even labelled — a section is one by its role (summary, key findings, themes, insights, takeaways, evidence, results, friction findings), not by its heading. It is never counted in n, frequencies or clusters and never quoted; it goes to Hypotheses or to one `Simulated input — hypotheses only` line, shown only when such input exists. A Sources row or an index field (a repository entry) may name it with its label, never counting it. `assumed` may appear in those sections only with its label.

**6c — Frontier (P10).** On a claim presented as a finding, verdict, root cause or recommendation — not on a labelled hypothesis — any of:
- a **causal claim on observational data** (before/after, correlation, co-occurrence with a release or anomaly) without a randomised test, holdout or flag-off control — a randomised A/B readout is exempt;
- a **claim about user motivation or needs** with no real-user source (6a);
- a **claim that needs tacit organisational context** found in no accessible source.

The skill keeps the supportable part, keeps the guess only as an `assumed` hypothesis, and adds one line next to the claim, worded in `user.language`, e.g. `⚠️ The data cannot settle this — the drop coincides with release 4.12; it cannot show the release caused it. Human step: a 2-week holdout on Android.` ("Hand back" is the protocol's name, not output wording.)

**6d — Output by run kind.**
- **Interactive:** labels plus the 6c lines.
- **Return payload:** classes and frontier flags in the payload's existing data-quality notes; the interactive caller renders them.
- **Scheduled or headless:** labels and the 6b handling (synthetic input set aside, one `Simulated input` line where such input exists); a frontier claim carries its human step inside its label, `[assumed — frontier: <human step>]`, and no 6c line or other new line is added.

Labels follow `pm-mental-model.md` §4 (class words in English, details in `user.language`); forward-looking numbers — targets, plans, forecasts, projections — carry no class, only their existing forecast / illustrative marker, while an unsourced input inside them is `assumed`.

---

## Gate emphasis — role extra checks (since v3.6.0)

`role_defaults.gate_emphasis` (`references/role-profiles.md` §2) names extra checks run **on top of** Gate Checks 1–6 — never instead of them, and never relaxing one. Gate Check 6 is baseline for every role and every kind of run, not a token; the token list below is unchanged. A skill applies a token only where it has a step for it (the "Applied by" column lists those skills); other tokens are ignored in that run. Automated runs apply none of their own; a skill invoked only for a return payload applies exactly the tokens its interactive caller passes, never the role's own. A failed extra check adds a ⚠️ caveat line to the metric or section (the statuses below stay the same) — never a new question and never a blocked run.

| Token | Extra check | Applied by |
|-------|-------------|-----------|
| `period-completeness` | Gate Check 1 also on context metrics, not only on the headline ones | product-analysis, cjm-research |
| `source-type` | Gate Check 5 marker on every source, context ones included | product-analysis, cjm-research, product-research |
| `comparability` | Compared teams / periods / segments share the metric definition, period length and population; non-comparable pairs are flagged, not ranked | product-analysis, product-reporter |
| `trend-vs-objective` | Every trend is shown against its objective or target, not only period-over-period | product-analysis, product-reporter |
| `market-recency` | External market data older than 12 months is flagged as stale | product-research, write-concept |
| `base-rates` | A forecast, bet or estimate states a base rate / outside view, or says that none is known | product-analysis, write-concept |
| `triangulation` | A qualitative finding is called conclusive only when two independent source types agree; the number of real users and the method are stated (keeping synthetic input out of findings is baseline Gate Check 6b since v3.8.0 — the `simulated` label is not repeated as a second ⚠️ line) | product-research, feedback-triage |
| `human-validated` | Themes synthesised by a model carry a `human-validated: yes/no` flag; since v3.9.0 a PM-first tag (`judgment-points.md` §9) never sets `yes` — only an explicit confirmation of the theme does | product-research, feedback-triage |
| `instrumentation` | The events behind a metric change are confirmed to fire as specified (tracking plan / event dictionary) before the change is trusted | product-analysis, cjm-research |
| `srm-exposure-peeking` | An A/B readout checks sample-ratio mismatch, exposure logging and early peeking before the verdict | product-analysis (A/B readout, also when experiment-tracker chains it) |
| `ci-vs-point` | Effects are reported with a confidence interval, not only a point estimate | product-analysis (A/B readout, also when experiment-tracker chains it) |
| `spec-readiness` | A spec names its outcomes, scope, constraints, prior decisions, breakdown and verification — the six elements of `artifact-style-gate.md` → Spec readiness (since v3.9.0); missing ones are flagged | requirements-creator (task-creator runs the same checklist for every user) |
| `nfr-present` | The NFR section exists and is not TBD | requirements-creator |
| `money-bridge` | A metric claim is linked to revenue / margin / CAC / LTV through `product.key_metrics` → `Revenue driver`; without a mapping the section's single line "No revenue mapping configured" is the whole result — no per-claim caveats | product-reporter, write-concept (business case) |
| `hippo-check` | A decision that leans on a senior opinion names the evidence behind it, or labels the input `[assumed — senior opinion: <who>]` | write-concept, product-reporter |

---

## Output statuses

After Gate Checks 1–5, each metric/source gets a status; Gate Check 6 then adds its class and any hand-back line and never changes the status:

- ✅ **Verified** — passed Gate Checks 1–5; ready for use in any output
- ⚠️ **Caveat** — passed with limitations (incomplete-period normalized, holiday-affected, single-source pending cross-validation, aging external source, cultural-fit caveat); inherit caveat into report
- ❌ **Blocked** — failed a critical check; do not use in final report without resolution; either gather additional source, exclude metric, or inform user. Gate Check 6 never blocks.

**If Blocked metrics > 0:**
- Return to data acquisition step to gather missing sources
- Or inform the user that analysis cannot complete without additional inputs
- Never silently drop blocked metrics — surface them explicitly

---

## Mandatory disclosures in final reports

For any metric / claim cited in the final report:

1. **Inline period/context annotation** (Gate Check 4)
2. **Source count** in Sources section, with type markers (Gate Check 5)
3. **Caveat inheritance** — if metric was ⚠️ Caveat, the caveat must be visible in the section that cites it
4. **Holiday/period flag** for any metric where Gate Check 2 raised a flag
5. **Methodology change disclosure** for any metric where Gate Check 3 deep verification was triggered
6. **Evidence class** (Gate Check 6, since v3.8.0) with each cited number or quote; `simulated` / `assumed` visible on the item; each hand-back line stays in the section that cites its claim

---

## Anti-patterns

Each is a real failure shape, illustrated on a **fictional** product with two revenue streams (Marketplace and Storefront). Substitute your own metrics — the arithmetic is the lesson, the numbers are not data.

### Anti-pattern 1: Incomplete-period extrapolation

> "Sessions 01.06.2026 = 1.10M vs May 4.60M = -76% PoP — organic catastrophe"

**Reality:** 01.06.2026 held 7 days of data (the extract ran on 8.06.2026). Normalized: 1.10M × 30/7 = 4.71M ≈ May's 4.60M. No catastrophe — the period was incomplete, not the traffic.

### Anti-pattern 2: Week-1 YoY trap

> "Marketplace GMV -29% YoY vs Storefront GMV -8.6% YoY. Marketplace is degrading 3.4× faster."

**Reality:** that window is Week 1 (Jan 1-7) — a holiday cut. Across 18 of the year's other 19 weeks, **both** streams grow YoY. The real story is a share shift (Marketplace 19.6% → 16.4% of the mix), not an absolute decline — and a ratio of two holiday artifacts ("3.4× faster") is an artifact squared.

### Anti-pattern 3: Cascading derived claim

A single unverified "-29% / -8.6% / 3.4×" propagated into 5+ artifacts: CJM diagnostics v.1-v.3, the project mission deck v.3-v.5, the triangulation doc v.1-v.3, the phase plan v.1-v.3, plus local vault copies. Re-verification at each propagation step would have caught it at step 1 instead of step 5.

### Anti-pattern 4: Missing inline-period annotation

> "Checkout CR 0.99%" — no period, no source, no methodology

**Reality:** the reader cannot tell whether this is 12-month rolling, one quarter, a snapshot, or an all-time average. The number loses its meaning the moment it is copied out of the document it was born in.

### Anti-pattern 5: Synthetic persona quoted as a finding

> "Key finding: sellers abandon onboarding because it feels bureaucratic — «I just want to list my first product» (Seller, 34)"

**Reality:** the quote came from a model playing a persona. Nobody said it; it cannot be a finding, a count or a quote (Gate Check 6b).

### Anti-pattern 6: Causal claim on observational data

> "Release 4.12 caused the +3.1% checkout lift"

**Reality:** the lift coincides with the release; with no holdout or flag-off control the data cannot separate the release from seasonality, marketing or mix (Gate Check 6c).

---

## Correct patterns

The same claims, written so they survive being copied out of context (same fictional product).

### Pattern 1: Verified period
> "Sessions June 2026 normalized: 1.10M × 30/7 = 4.71M (full-month equivalent from a 7-day extract on 8.06.2026, `<sessions workbook>`)"

### Pattern 2: Holiday-aware YoY
> "Marketplace GMV +20% YoY (June 2025 → June 2026, weeks 22-23 of both years, non-holiday window). Cross-validated: `<GMV workbook>` YtoY view + `<orders dashboard>` (order count +51% YoY in the same week)."

### Pattern 3: Re-verified derived claim
> "Marketplace grows +20% YoY but slower than Storefront (+42% YoY) — mix share 19.6% → 16.4% (`<GMV workbook>` YtoY, cross-validated). NOT '3.4× faster degradation' — that was a Week-1 holiday cut, not a trend."

### Pattern 4: Inline-period annotation
> "Checkout CR 0.99% (12mo rolling, 1.06.2025 → 7.06.2026, `<funnel workbook>` Overview view, cross-validation pending on `<CJM master dashboard>`)"

### Pattern 5: Synthetic input kept out of findings
> Key findings cite only the six real interviews (n = 6, `reported`). "Simulated input — hypotheses only: three persona answers suggest onboarding feels bureaucratic (`simulated`) → interview 5 new sellers to check."

### Pattern 6: Coincidence plus hand-back
> "Checkout CR +3.1% (measured · 2 weeks after vs 2 weeks before release 4.12, `<funnel workbook>`) — coincides with the release. ⚠️ The data cannot settle this — no holdout ran. Human step: a 2-week holdout on Android."

---

## Cross-skill applicability

| Skill | Step name | Trigger |
|-------|-----------|---------|
| `cjm-research` | Step 3.5 — Data Integrity Gate | Between Step 3 (Load CJM data) and Step 4 (Anomaly detection) |
| `product-analysis` | Step 1.5 — Data Integrity Gate | Between Step 1 (Initialization and data acquisition) and Step 2 (Analysis engine) |
| `product-research` | Step 1.5 — Source Validation Gate | Between Step 1 (Deep discovery) and Step 2 (Research execution) |
| `feedback-triage` | Step 2 (Gate Check 1) and Step 4 (Gate Check 6) | Period completeness at intake; classes and `simulated` exclusion before themes are reported |
| `brainstorm-features` | Debate evidence pack | Facts E# carry their Gate Check 6 class; A# keep their label — `assumed`, or `simulated` for synthetic input (`debate-protocol.md`) — no ICE adjustment from status |

Gate Check 6 sub-steps: cjm-research **3.5.g**, product-analysis **1.5.g**, product-research **1.5.g**, feedback-triage **Step 4**; product-reporter applies 6a and the 6c causal rule to a cause of deviation in its Step 2.5.

---

## Implementation order

When a skill invokes this protocol:

1. Acquire all candidate metrics / sources (skill-specific step)
2. Apply Gate Check 1 (Period/Context Completeness) to each → mark as Pass/Fail
3. Apply Gate Check 2 (Seasonal/Cultural Screening) to each → mark as Pass/Flag
4. Apply Gate Check 3 (Multi-Source Cross-Validation) to each → mark as Pass/Caveat/Fail
5. Apply Gate Check 4 (Inline Annotation) format → prepare annotated strings
6. Apply Gate Check 5 (Source Type Marker) → tag each source
7. Compute status per metric: ✅ Verified / ⚠️ Caveat / ❌ Blocked
8. Apply Gate Check 6 (Evidence Class & Frontier) to every cited item → class; collect hand-back lines (never a status change)
9. If any Blocked → halt or inform user before proceeding
10. Pass Verified/Caveat metrics to the next analysis step
11. Carry caveats, classes and hand-back lines through to the final report

---

## Reference sources catalog

Gate Check 3 (Multi-Source Cross-Validation) needs to know **which second source** validates a given metric. That mapping is product-specific and lives in `local-context.md` under `data_sources_catalog` — never in this file. Build it once per product; the skills read it.

Shape (one row per metric that matters, filled with your own sources):

| Metric | Primary source | Cross-validation | Methodology doc |
|--------|----------------|------------------|-----------------|
| `<GMV YoY>` | `<workbook + view>` | `<a second, independently-built source>` | `<attribution/methodology page>` |
| `<Conversion rate>` | `<workbook + view>` | `<funnel dashboard>` | — |
| `<Traffic mix>` | `<acquisition workbook>` | `<web analytics>` | — |
| `<Stage drop-off>` | `<CJM funnel>` | `<same funnel, sub-segments>` | — |

Rules for a usable catalog:
- The cross-validation source must be **independently built** — the same workbook under a different filter is not a second source (it inherits the same methodology error).
- Name the **view**, not just the workbook: "workbook X, YtoY view" and "workbook X, Overview view" can disagree, and Gate Check 3 needs to know which one the number came from.
- A metric with no second source is not blocked — it is ⚠️ Caveat, and the caveat travels with it into the report (Gate Check 3).
- Where a methodology doc exists (attribution rules, metric definitions), link it: it is what resolves a cross-validation disagreement.
