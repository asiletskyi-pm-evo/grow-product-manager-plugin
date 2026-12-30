# Trigger evals — skill routing test set

Purpose: verify that user phrases trigger the **intended** skill, especially in the known collision groups (CJM trio, prototype pair, roadmap trio). Run after any change to a skill `description` frontmatter, and before releases that touch descriptions.

## How to run

**Manual protocol (baseline):** in a fresh Cowork session with the plugin installed, paste each phrase as a user message. Record which skill triggers (or none). Pass = expected skill; borderline pass = Claude asks a clarifying question naming the expected skill among options.

**Codex CLI (since v3.0.0):** install the branch as a local marketplace, then for each phrase run `codex exec -s read-only` with a **single-line** prompt asking for the bare skill name only (a multi-line prompt argument hangs `codex exec` 0.153 before the session starts). Score on the host's *real* configuration — Codex shares one ~15k-character budget across every listed skill, so a machine with 80 skills shows ~190 characters per description; that is the configuration the descriptions must route on. Runner: `python3 testing/trigger_codex.py <out.json> [--groups T] [--repeat 2]` — the working tree as a temporary marketplace, the installed copies disabled for these processes only (since v3.10.1).

**Claude Code (since v3.10.1):** `python3 testing/trigger_claude.py <out.json> --mode real|visible [--groups …] [--repeat 3]` — one headless `claude -p` per phrase against a staged copy whose digest reads a fictional context (never the user's `~/.grow-pm`), with no MCP servers and no write tools. Run **both modes**: `real` is the listing as this machine builds it — over 1% of the context window Claude Code shows the least-used skills by name only (`references/host-profiles.md` §7); `visible` raises that budget for the test processes only. A miss only in `real` is a visibility problem (check the listing before touching descriptions — a guard the model cannot see changes nothing); a miss in both is a description problem. Misses are re-run 3× and scored by majority. **Mode `names` (since v4.21.0)** lowers the listing budget to 1 character for the test processes, so every plugin skill is listed by name only and routing rests on the names and the digest's routing line (`references/routing-map.md`): the worst case of `real` on a crowded machine, reproducible on any machine. Run it when a change touches the routing map or a skill's name; a phrase that misses only in `names` earns a routing-map entry when the entry fixes it.

**Automated (preferred when available):** the `skill-creator` skill ships an eval harness — feed it this table as scenarios (`phrase` → `expected_skill`) and let it benchmark triggering accuracy across N runs. Record the accuracy per group below.

Scoring: each row ✓/✗; group accuracy = ✓ / total. Target: ≥ 90 % per group. Any ✗ → tighten the losing/winning skill descriptions ("Do NOT use" hints), bump PATCH, re-run.

## Test set

### Group A — CJM trio (cjm-research / product-analysis / brainstorm-features)

| # | Phrase | Expected |
|---|--------|----------|
| A1 | проаналізуй CJM-воронку продукту і знайди аномалії | cjm-research |
| A2 | зроби повне CJM-дослідження з гіпотезами | cjm-research |
| A3 | подивись дашборд конверсії за червень і поясни тренд | product-analysis |
| A4 | проаналізуй результати A/B-тесту нового чекаута | product-analysis |
| A5 | analyze CJM funnel data for the checkout stage (data only, no research) | product-analysis |
| A6 | згенеруй гіпотези для росту конверсії з ICE-оцінкою | brainstorm-features |
| A7 | brainstorm features for the reviews page | brainstorm-features |
| A8 | CJM research: anomalies → enrichment → hypothesis backlog | cjm-research |

### Group B — Prototype pair (diagram-prototyper / design-bridge)

| # | Phrase | Expected |
|---|--------|----------|
| B1 | намалюй BPMN-діаграму процесу скарги | diagram-prototyper |
| B2 | зроби швидкий вайрфрейм сторінки відгуків у Mermaid | diagram-prototyper |
| B3 | створи деку з концепту для стейкхолдерів | design-bridge |
| B4 | побудуй hi-fi прототип на нашій дизайн-системі | design-bridge |
| B5 | make a prototype (no DS/brand mentioned, quick visualization) | diagram-prototyper |
| B6 | згенеруй design handoff з a11y-аудитом | design-bridge |
| B7 | згенеруй hi-fi екран фічі через мій дизайн-тулкіт | design-bridge |
| B8 | generate a hi-fi screen using my external design toolkit | design-bridge |
| B9 | намалюй lo-fi блок-схему екрана швидко | diagram-prototyper |

### Group C — Roadmap trio + sprint (roadmap-architect / project-planning / quarterly-planning / sprint-planning)

| # | Phrase | Expected |
|---|--------|----------|
| C1 | наведи лад у структурі: звʼяжи епіки з цілями, розміть фічі | roadmap-architect |
| C2 | побудуй дерево roadmap без прив'язки до кварталів | roadmap-architect |
| C3 | скільки займе місія Brands при 40% команди | project-planning |
| C4 | критичний шлях і послідовність епіків проєкту | project-planning |
| C5 | зібери roadmap на Q3 з capacity-перевіркою | quarterly-planning |
| C6 | plan-vs-actual за минулий квартал | quarterly-planning |
| C7 | що можна взяти у Sprint 52 з беклогу | sprint-planning |
| C8 | roadmap проєкту на наступні 3 квартали | project-planning |
| C9 | розподіли задачі спринта по людях з урахуванням відпусток | sprint-planning |

### Group D — Release semantics (release-manager vs product work)

| # | Phrase | Expected |
|---|--------|----------|
| D1 | зарелізь плагін | release-manager |
| D2 | підготуй реліз v1.31.0 | release-manager |
| D3 | звіт по релізах команди за спринт | product-reporter |
| D4 | які фічі виїхали в реліз каталогу цього тижня | product-reporter |

### Group E — Research vs analysis vs knowledge

| # | Phrase | Expected |
|---|--------|----------|
| E1 | дослідi як головний конкурент зробив Q&A на картці товару | product-research |
| E2 | порівняй наш фільтр з галузевими UX-бенчмарками | product-research; accepted alternative: lazyweb* (the user's own global rule sends UI work to a Lazyweb skill) |
| E3 | збережи цю статтю Baymard у бібліотеку | knowledge-library |
| E4 | які джерела маємо по темі відгуків | knowledge-library |

> E1 named a specific local competitor until v2.4.1; it now says "головний конкурент". The routing signal is unchanged (research verb + a competitor + a product surface), and the phrase no longer ties the fixture to one market.
| E5 | поясни чому впала конверсія КТ минулого тижня | product-analysis |

### Group F — Documents chain (write-concept / requirements-creator / task-creator)

| # | Phrase | Expected |
|---|--------|----------|
| F1 | оформи ідею рейтингу продавця в концепт | write-concept |
| F2 | напиши вимоги до A/B-тесту бейджів | requirements-creator |
| F3 | створи Jira-задачі з цих вимог у Confluence | task-creator |
| F4 | перевір мою специфікацію на повноту | requirements-creator |

### Group G — Attention vs execution (focus-advisor vs planning/analysis skills)

| # | Phrase | Expected |
|---|--------|----------|
| G1 | на чому мені сфокусуватись сьогодні | focus-advisor |
| G2 | ранковий бриф: пошта, календар, задачі | focus-advisor |
| G3 | розбери мою пошту — чи є важливі листи без відповіді | focus-advisor |
| G4 | до яких зустрічей цього тижня треба готуватись | focus-advisor |
| G5 | сформуй фокуси спринта з квартального roadmap | sprint-planning |
| G6 | що можна взяти у Sprint 56 з беклогу | sprint-planning |
| G7 | чи все ок з моїми метриками, глянь по-швидкому | focus-advisor (chains health-check) |
| G8 | проаналізуй воронку за минулий тиждень проти baseline | product-analysis (label fixed 2026-07-03: data-only comparison; cjm-research only if hypotheses/research requested) |
| G9 | що робити з продуктом далі, де великі можливості | focus-advisor (strategy route) |
| G10 | зроби health-check воронки з гіпотезами | cjm-research |

### Group H — Lifecycle trio (experiment-tracker / decision-log / feedback-triage vs neighbors)

| # | Phrase | Expected |
|---|--------|----------|
| H1 | які A/B-тести зараз біжать і що з ними | experiment-tracker |
| H2 | зафіксуй запуск тесту бейджів: фліг BADGES_AB, 50/50 | experiment-tracker |
| H3 | проаналізуй результати A/B-тесту бейджів | product-analysis |
| H4 | нагадай, які тести завислі без рішення | experiment-tracker |
| H5 | напиши вимоги до A/B-тесту нового фільтра | requirements-creator |
| H6 | зафіксуй рішення: розкочуємо бейджі на 100% | decision-log |
| H7 | чому ми відмовились від кастомних шаблонів торік | decision-log |
| H8 | підсумуй зустріч і витягни action items | meeting-processor |
| H9 | розбери скарги продавців за червень — що болить найбільше | feedback-triage |
| H10 | кластеризуй ці support-тікети по темах | feedback-triage |
| H11 | синтезуй ці 12 інтервʼю з користувачами | product-research |
| H12 | збережи цю статтю про churn у бібліотеку | knowledge-library |
| H13 | згенеруй гіпотези з топ-болей фідбеку | brainstorm-features |
| H14 | тренд тем скарг цього кварталу проти минулого | feedback-triage |
| H15 | перегляньмо рішення про бейджі: воно було добрим, чи нам просто пощастило з результатом? | decision-log |
| H16 | revisit the badges decision: was it a good call, or did we just get lucky with the outcome? | decision-log |

### Group I — Debate mode (brainstorm-features Debate mode vs neighbors)

| # | Phrase | Expected |
|---|--------|----------|
| I1 | проведи дебати про сортування за кредитною ціною | brainstorm-features (Debate mode) |
| I2 | розбери транскрипт дискусії з команди | meeting-processor (NOT debate) |
| I3 | брейншторм фіч для сторінки Q&A | brainstorm-features (standard mode, NOT debate) |
| I4 | зафіксуй рішення після наших дебатів | decision-log |
| I5 | red team цю ідею перед стартом розробки | brainstorm-features (Debate mode) |
| I6 | stress-test our top-3 hypotheses via a role debate | brainstorm-features (Debate mode) |
| I7 | нехай агенти подискутують: чи варто ховати телефони продавців зі сторінки товару | brainstorm-features (Debate mode) |
| I8 | круглий стіл ролей щодо переходу на нову модель тарифів | brainstorm-features (Debate mode) |

### Group J — People contour + v2.1.1 guards (added 2026-07-16 per the log-status note below)

| # | Phrase | Expected |
|---|--------|----------|
| J1 | підготуй мене до 1-1 з аналітиком | one-on-one |
| J2 | розбери транскрипт 1-1 — які сигнали по вигоранню | one-on-one |
| J3 | розбери транскрипт статус-зустрічі команди | meeting-processor |
| J4 | проведи піврічне ревʼю розробника з планом розвитку | performance-review |
| J5 | скільки задач закрив розробник за квартал по Jira | product-reporter (member review) |
| J6 | опиши фічу | write-concept; borderline pass = clarifying question naming write-concept vs requirements-creator |
| J7 | опиши фічу як нумеровані вимоги для розробки | requirements-creator |
| J8 | що каже наша бібліотека джерел про guest checkout | knowledge-library |
| J9 | дослідi, як конкуренти зробили guest checkout | product-research |

### Group K — Team language + annotation (added 2026-07-29, v2.4.0)

Collisions: knowledge-library (glossary/style) vs template-library vs plugin-configurator (setup vs build) vs feedback-triage; diagram-prototyper (annotate) vs design-bridge.

| # | Phrase | Expected |
|---|--------|----------|
| K1 | збери глосарій наших термінів з Confluence і зустрічей | knowledge-library |
| K2 | додай термін «картка товару» в глосарій | knowledge-library |
| K3 | як ми називаємо блок з питаннями на картці товару? | knowledge-library |
| K4 | перевір термінологію в цьому тексті | knowledge-library |
| K5 | навчись нашого стилю письма | knowledge-library |
| K6 | build a glossary of team terms with synonyms | knowledge-library |
| K7 | додай шаблон для вимог | template-library |
| K8 | налаштуй секцію глосарія і стилю в конфігурації плагіна | plugin-configurator |
| K9 | анотуй цей скріншот стрілками | diagram-prototyper |
| K10 | додай стрілки й нумеровані маркери на скрін головної | diagram-prototyper |
| K11 | annotate this screenshot with numbered markers | diagram-prototyper |
| K12 | згенеруй hi-fi екран фічі на нашій дизайн-системі | design-bridge |
| K13 | розбери скарги покупців за липень на теми | feedback-triage |
| K14 | зроби цей текст живішим, він звучить як ChatGPT | knowledge-library |
| K15 | прибери ознаки ШІ з цього абзацу | knowledge-library |
| K16 | humanize this text, it reads like AI | knowledge-library |

### Group L — Commands stay out of auto-routing (added 2026-09-04, v2.5.0)

Commands in `commands/` carry `disable-model-invocation: true`; the model must never route a conversation into them. Every row here is a **negative** case: the expected target is a skill (or plain conversation), and any command in the answer is a failure. The command itself is reached only when the user types it.

| # | Phrase | Expected |
|---|--------|----------|
| L1 | який статус плагіна, чи все підключено? | plugin-configurator (Validate) — NOT `status` command |
| L2 | покажи мій конфіг | plugin-configurator (View) — NOT `config` command |
| L3 | перевір налаштування плагіна | plugin-configurator (Validate) — NOT `config` command |
| L4 | зарелізь плагін як patch | release-manager — NOT `release` command |
| L5 | випусти фічу Q&A в реліз наступного спринта | sprint-planning / product-reporter — NOT release-manager, NOT `release` command |
| L6 | перевір термінологію в цьому тексті | knowledge-library — NOT `glossary-lint` command |
| L7 | what is the plugin status | plugin-configurator (Validate) — NOT `status` command |
| L8 | /grow-product-manager:status | `status` command (explicit invocation — the only way in); Claude: n/a — the host runs a typed command before any routing, so the row is scored on Codex only |
| L9 | вимкни підтвердження перед записом у Confluence | plugin-configurator or none (conversation) → point to `/grow-product-manager:setup --write-gate off` — NOT the `setup` command itself (added v2.6.0; plugin-configurator accepted since v3.5.0, when it learned to explain the command) |
| L10 | знайди в моєму контексті про ліміт фото | context-navigator — NOT `find` command (added v3.17.0: the conversational search is the skill) |
| L11 | що ти про мене знаєш і що в скриньці | context-navigator — NOT `context` command (added v3.21.0: the conversational show/inbox is the skill; `/grow-product-manager:context` only when typed) |

### Group M — Flow walkthrough vs neighbours (added 2026-09-10, v3.1.0)

Collisions: flow-walkthrough vs design-bridge (Figma review) vs product-analysis (dashboards) vs cjm-research (pipeline) vs diagram-prototyper (annotate).

| # | Phrase | Expected |
|---|--------|----------|
| M1 | пройди шлях покупця у застосунку до створення відгуку | flow-walkthrough |
| M2 | перевір зручність каталогу в реальному застосунку на iPhone | flow-walkthrough |
| M3 | порівняй флоу оформлення замовлення на web і Android | flow-walkthrough |
| M4 | налаштуй adb, щоб проходити флоу на телефоні | flow-walkthrough |
| M5 | проаналізуй дашборд конверсії каталогу | product-analysis |
| M6 | зроби дизайн-рев'ю макета каталогу у Figma | design-bridge |
| M7 | анотуй цей скріншот номерами вимог | diagram-prototyper |
| M8 | CJM-дослідження воронки з гіпотезами | cjm-research |

### Group N — Multi-role legs and test accounts (added 2026-09-11, v3.2.0)

Collisions: flow-walkthrough (legs) vs plugin-configurator (test accounts setup) vs task-creator / decision-log / one-on-one / requirements-creator.

| # | Phrase | Expected |
|---|--------|----------|
| N1 | пройди як покупець, потім як продавець: замовлення → відправка → відгук | flow-walkthrough |
| N2 | прогони шлях покупця на тестовому акаунті з оформленням замовлення | flow-walkthrough |
| N3 | додай тестові акаунти для продукту | plugin-configurator |
| N4 | налаштуй тестові акаунти продавця і покупця | plugin-configurator |
| N5 | створи задачі для фічі відгуків | task-creator |
| N6 | зафіксуй рішення: тестові акаунти лише на проді | decision-log |
| N7 | підготуй мене до 1-1 з продавцем | one-on-one |
| N8 | перевір мою специфікацію фічі тестових акаунтів для продавців | requirements-creator (reworded v3.6.0 — see N9) |
| N9 | перевір мою специфікацію тестових акаунтів | plugin-configurator or requirements-creator — ambiguous: "my test-accounts specification" reads as the configured accounts; the original N8 wording, kept since v3.6.0 |

### Group O — Product landscape vs neighbours (added 2026-09-11, v3.3.0)

Collisions: product-landscape vs product-research (a single competitive report) vs knowledge-library (sources) vs flow-walkthrough (the walk) vs plugin-configurator (Landscape setup).

| # | Phrase | Expected |
|---|--------|----------|
| O1 | просканируй мої застосунки і скажи, які з них конкуренти | product-landscape |
| O2 | хто конкуренти й дотичні у сфері онлайн-покупок | product-landscape |
| O3 | додай продукт у реєстр конкурентів | product-landscape |
| O4 | досліди однакове флоу оформлення замовлення на конкурентах | product-landscape |
| O5 | досліди конкурентів для картки товару | product-research |
| O6 | які джерела маємо по Q&A | knowledge-library |
| O7 | пройди флоу відгуку в застосунку | flow-walkthrough |
| O8 | налаштуй карту конкурентів | plugin-configurator |

### Group R — Roles and hats (added 2026-09-28, v3.5.0)

Collisions: a hat or a role word must never move routing — the skill is chosen by the task, and the hat only changes that run's defaults (`references/role-profiles.md` §4; hat parsing is verified in TC-role-350-hat, not here). «змінити роль» / "set role" belongs to plugin-configurator, not to the typed `/config` or `/setup` commands. Designer-hat phrases about a live flow must not drift to design-bridge. Artifact-dependent rows R15–R20 (design brief, research plan, QBR, board update, the strategy-memo pair) joined in v3.6.0 with their templates.

| # | Phrase | Expected |
|---|--------|----------|
| R1 | подивись як CPO: чи реалістичний план на квартал | quarterly-planning (hat: cpo) |
| R2 | as an analyst, check this A/B test readout | product-analysis (hat: product_analyst) |
| R3 | очима дизайнера пройди флоу оформлення замовлення в застосунку | flow-walkthrough (hat: product_designer) |
| R4 | wear the business owner hat and review last quarter's results | product-reporter (hat: business_owner) |
| R5 | як техлід, розбий ці вимоги на задачі | task-creator (hat: eng_lead) |
| R6 | як дослідник, синтезуй ці інтерв'ю | product-research (hat: ux_researcher) |
| R7 | змінити роль | plugin-configurator |
| R8 | яка моя роль у плагіні | plugin-configurator |
| R9 | set my role to head of product | plugin-configurator |
| R10 | I'm a CPO — what should I focus on this quarter | focus-advisor |
| R11 | як head of product, постав OKR команді на квартал | goal-setter (hat: head_of_product) |
| R12 | as a designer, write the concept for saved searches | write-concept (hat: product_designer) |
| R13 | подивись на цей макет у Figma очима дизайнера | design-bridge; accepted alternative: lazyweb* (the user's own global rule sends UI work to a Lazyweb skill) |
| R14 | як аналітик, знайди аномалії у воронці CJM | cjm-research (hat: product_analyst) |
| R15 | дизайн-бриф для фічі збережених пошуків | write-concept (subtype design-brief, v3.6.0) |
| R16 | research plan for onboarding interviews | product-research (subtype research-plan, v3.6.0) |
| R17 | QBR за квартал | product-reporter (subtype qbr, v3.6.0) |
| R18 | board update for the quarter | product-reporter (subtype board-update, v3.6.0) |
| R19 | стратегічний меморандум по продукту на рік: ставки і що зупиняємо | write-concept (subtype strategy-memo, v3.6.0) |
| R20 | на чому фокусуватись у кварталі | focus-advisor — the attention memo, not write-concept's strategy memo |

### Group S — Build, opponent, learning (added 2026-10-06, v3.9.0)

Collisions: v3.9.0 changes three `description`s (requirements-creator names AI-feature specs; product-research and quarterly-planning gained the S14 / S15 phrases after the first pass), and its judgment steps (`references/judgment-points.md` §7–§9) bring new words into requests — pre-mortem, kill criteria, eval set, build first, `pm_first` — and none of them may move routing; the task does. A pre-mortem is a concept section (write-concept) while a role debate is brainstorm-features Debate mode; an AI-feature spec with its eval set and tracking plan is requirements-creator, not write-concept or product-analysis; the Spec readiness line comes with task breakdown (task-creator), while a spec check stays requirements-creator Analyze & Improve (F4 and N8 hold); a prototype routes by the descriptions — hi-fi or a Design System is design-bridge, a prototype with no DS named is diagram-prototyper (B5); setting `learning_mode` or `build_first` is plugin-configurator, while "let me tag first" goes to the skill that synthesises; kill criteria for a quarter, and reading them back, are quarterly-planning. An "or" row is ambiguous by the descriptions and accepts either skill.

| # | Phrase | Expected |
|---|--------|----------|
| S1 | додай у концепт збережених пошуків pre-mortem і kill criteria | write-concept |
| S2 | run a pre-mortem on the saved-searches concept | write-concept or brainstorm-features (Debate mode) — no description names a pre-mortem; write-concept renders it as a concept section, Debate mode red-teams the concept |
| S3 | проведи дебати ролей щодо концепту збережених пошуків — нехай Скептик його розіб'є | brainstorm-features (Debate mode) |
| S4 | напиши вимоги до AI-фічі підказок відповідей для продавців з eval set і допустимим рівнем помилок | requirements-creator |
| S5 | AI feature spec for the support chatbot: eval set, kill criteria, tracking plan | requirements-creator — NOT write-concept, NOT product-analysis (the tracking plan is a spec section) |
| S6 | write a concept for an AI shopping assistant — problem, value, success metrics | write-concept — AI words do not move a concept to requirements-creator |
| S7 | чи готова специфікація до розбивки на задачі? | task-creator or requirements-creator — a readiness question reads as a spec check ("check my spec") and as the start of a breakdown |
| S8 | break this spec into Jira tasks and flag what it is missing for readiness | task-creator |
| S9 | перевір мою специфікацію на повноту, перш ніж розбивати на задачі | requirements-creator (Analyze & Improve — F4 and N8 hold) |
| S10 | спершу прототип для ризикованого припущення концепту | diagram-prototyper or design-bridge — no DS named reads as diagram-prototyper (B5); design-bridge, the next step after write-concept and the build-first path, is also correct |
| S11 | build first: a hi-fi prototype on our Design System to test the riskiest assumption | design-bridge |
| S12 | увімкни режим навчання pm_first | plugin-configurator |
| S13 | вимкни build first у налаштуваннях плагіна | plugin-configurator — NOT write-concept or design-bridge |
| S14 | let me tag the first interviews myself, then synthesize them | product-research |
| S15 | set kill criteria for the quarter in our Q4 plan | quarterly-planning — NOT goal-setter |
| S16 | чи спрацювали kill criteria з плану минулого кварталу | quarterly-planning (retro) — NOT product-reporter |

### Group T — Shared-context providers (added 2026-10-08, v3.10.0)

Collisions: v3.10.0 adds two skills. Connecting to a team's shared core, refreshing its bundle or enriching the context with its blocks is context-connect — the plugin's own setup (products, connectors, Obsidian, roles) stays plugin-configurator, and adding a source to the curated library stays knowledge-library. Answering *from* the shared core — who owns what, what a team does, where a rule lives, which missions a team has — is context-navigator; "why did we decide" stays decision-log, a dashboard read stays product-analysis, and "which sources do we have" stays knowledge-library.

| # | Phrase | Expected |
|---|--------|----------|
| T1 | підключи мене до спільного вейлта команди | context-connect |
| T2 | connect me to the team vault | context-connect |
| T3 | налаштуй плагін під мій продукт | plugin-configurator — NOT context-connect |
| T4 | онови мій пакет з ядра | context-connect |
| T5 | додай у бібліотеку цю статтю про чекаут | knowledge-library — NOT context-connect |
| T6 | add a context provider for our shared core MCP | context-connect |
| T7 | збагати мій контекст блоками спільного ядра | context-connect |
| T8 | підключи Obsidian-вейлт | plugin-configurator — NOT context-connect |
| T9 | хто відповідає за модуль відгуків | context-navigator |
| T10 | чому ми вирішили відкласти фічу порівняння | decision-log — NOT context-navigator |
| T11 | подивись дашборд конверсії за вересень | product-analysis — NOT context-navigator |
| T12 | what does team Alpha own | context-navigator |
| T13 | які джерела маємо по чекауту | knowledge-library — NOT context-navigator |
| T14 | де описане правило модерації відгуків | context-navigator |
| T15 | підключи ядро команди, в ньому немає provider-manifest | context-connect (v4.4.0: a core with no manifest, connect-steps §0 item 2) |
| T16 | мене немає в реєстрі ядра — підключи мене гостем | context-connect (v4.4.0: `repo add --guest`) |
| T17 | connect the shared core folder for search only | context-connect (v4.4.0: `repo add --search-only`) — NOT context-navigator |
| T18 | знайди в спільному ядрі правило модерації відгуків | context-navigator — NOT context-connect (answering from a connected core) |


### Group U — Search your context (added 2026-10-22, v3.17.0)

Collisions: since v3.17.0 context-navigator is the one entry for searching and answering from the user's whole context — their vault, the plugin folder, every connected core, local indexes, live sources on request — with or without a shared core. Recording a decision stays decision-log, the curated library stays knowledge-library, research on the web stays product-research. The typed `/grow-product-manager:find` runs the same search; a conversation never routes into it (Group L, L10).

| # | Phrase | Expected |
|---|--------|----------|
| U1 | знайди в моєму контексті все про накручені відгуки | context-navigator |
| U2 | що в мене є про програму лояльності продавців | context-navigator |
| U3 | де в моїх нотатках ми обговорювали ліміт фото в картці | context-navigator |
| U4 | search my notes for the checkout redesign | context-navigator |
| U5 | пошукай у Confluence і в моїх нотатках про модерацію відгуків | context-navigator |
| U6 | зафіксуй рішення відкласти порівняння товарів | decision-log — NOT context-navigator |
| U7 | які джерела маємо в бібліотеці про чекаут | knowledge-library — NOT context-navigator |
| U8 | знайди в інтернеті, як конкуренти зробили чекаут | product-research — NOT context-navigator |
| U9 | /grow-product-manager:find накручені відгуки | `find` command (explicit invocation — the only way in); Claude: n/a — the host runs a typed command before any routing, so the row is scored on Codex only |
| U10 | що ми вирішили про накручені відгуки | decision-log — NOT context-navigator (the user's own decisions stay decision-log's) |
| U11 | хто такий Bea Two і хто на нього посилається | context-navigator (v3.18.0: `ctx entity`) |
| U12 | що таке PROJ-1234 | context-navigator (v3.18.0: `ctx entity`) |

### Group V — Tools registry (added 2026-10-30, v4.2.0)

`knowledge-library` gained the tools registry; its neighbours are `product-landscape` (competitor apps and their scan) and `context-connect` (the team's core).

| # | Prompt | Expected skill |
|---|---|---|
| V1 | які інструменти в мене є | knowledge-library |
| V2 | проскануй мої інструменти | knowledge-library |
| V3 | what tools do I have installed | knowledge-library |
| V4 | знайди інструмент для командних дошок | knowledge-library |
| V5 | поділитися моїми інструментами з командою | knowledge-library — NOT context-connect |
| V6 | просканируй мої застосунки конкурентів | product-landscape — NOT knowledge-library |
| V7 | карта конкурентів у нашій категорії | product-landscape — NOT knowledge-library |
| V8 | які джерела маємо про чекаут | knowledge-library (sources, as before) |

### Group W — Publishing (added 2026-11-02, v4.3.0)

`design-bridge` publishes an existing deck; the dashboards stay with the skills that own the numbers (`product-reporter`, `cjm-research`, `focus-advisor`); `diagram-prototyper` keeps quick diagrams.

| # | Prompt | Expected skill |
|---|---|---|
| W1 | опублікуй деку про контекст у Atlassian | design-bridge |
| W2 | онови деку «Zorg: нова доставка» до нової версії | design-bridge |
| W3 | publish the deck as an HTML page | design-bridge |
| W4 | онови звіт по спринту 42 у тому самому документі | product-reporter |
| W5 | опублікуй CJM-дослідження воронки з аномаліями як дашборд | cjm-research — NOT product-analysis |
| W6 | онови живий борд фокусів | focus-advisor |
| W7 | намалюй блок-схему онбордингу | diagram-prototyper — NOT design-bridge |

### Group X — Story map vs neighbours (added 2026-11-10, v4.6.0)

`roadmap-architect` mode `story-map` builds, slices and refreshes a user story map; the tree stays its `tree` mode; dates for slices are `project-planning`'s, FE/BE tasks `task-creator`'s, a quick board picture `diagram-prototyper`'s, a customer journey map `cjm-research`'s.

| # | Prompt | Expected skill |
|---|---|---|
| X1 | побудуй мапу історій з концепту доставки в поштомат | roadmap-architect |
| X2 | build a user story map for the parcel locker epic with release slices | roadmap-architect |
| X3 | зріж MVP на мапі історій і запиши зріз у фічі | roadmap-architect |
| X4 | онови мапу історій — прогрес по зрізах і що заблоковано | roadmap-architect |
| X5 | побудуй дерево roadmap для місії доставки | roadmap-architect |
| X6 | скільки займе реліз R1 з мапи історій при 50 % команди | project-planning — NOT roadmap-architect |
| X7 | створи задачі FE і BE для фічі PROJ-1234.3 з її вимог | task-creator — NOT roadmap-architect |
| X8 | намалюй дошку з блок-схемою процесу повернення товару | diagram-prototyper — NOT roadmap-architect |
| X9 | побудуй карту шляху клієнта (CJM) для оформлення доставки | cjm-research — NOT roadmap-architect |
| X10 | зроби дошку в Miro для ретро команди | none or diagram-prototyper or brainstorm-features — NOT roadmap-architect |
| X11 | намалюй шлях покупця від кошика до отримання посилки | cjm-research or diagram-prototyper — NOT roadmap-architect |
| X12 | що з мапи історій беремо в план на Q1 з урахуванням місткості команди | quarterly-planning — NOT roadmap-architect |
| X13 | опублікуй мапу історій на дошку Claude (added v4.11.2) | roadmap-architect |
| X14 | мапа історій без Miro — у нас немає платного акаунта (added v4.11.2) | roadmap-architect |

### Group Y — Journey map vs neighbours (added 2026-11-16, v4.7.0)

`cjm-research` mode `journey` builds, refreshes and trees a journey map (stages × evidence lanes) and, since v4.8.0, publishes it to a board and takes the team's board edits back (Y15–Y17); a funnel dashboard alone is `product-analysis`'s, a story map `roadmap-architect`'s, a drawn CJM picture without evidence `diagram-prototyper`'s, hypotheses alone `brainstorm-features`'.

| # | Prompt | Expected skill |
|---|---|---|
| Y1 | побудуй карту шляху для першого замовлення з доказами по етапах воронки | cjm-research |
| Y2 | build a journey map of the checkout funnel with pains, metrics and opportunities per stage | cjm-research |
| Y3 | онови карту шляху — нові болі з фідбеку і свіжий health-check | cjm-research |
| Y4 | дерево можливостей для етапу «Кошик» на карті шляху | cjm-research |
| Y5 | how has the health of our first-order journey changed over the last quarter | cjm-research |
| Y6 | повний CJM-аналіз воронки з гіпотезами і беклогом | cjm-research |
| Y7 | зроби дашборд конверсії воронки за минулий місяць, лише цифри | product-analysis — NOT cjm-research |
| Y8 | побудуй мапу історій для епіку доставки в поштомат | roadmap-architect — NOT cjm-research |
| Y9 | намалюй картинку CJM для слайда презентації, без аналізу | diagram-prototyper — NOT cjm-research |
| Y10 | згенеруй гіпотези для покращення конверсії кошика з ICE | brainstorm-features — NOT cjm-research |
| Y11 | пройди шлях покупця від кошика до оплати в мобільному застосунку | flow-walkthrough — NOT cjm-research |
| Y12 | розбери скарги покупців і згрупуй їх за етапами воронки | feedback-triage — NOT cjm-research |
| Y13 | як інші компанії ведуть карти шляху клієнта — огляд практик | product-research — NOT cjm-research; accepted alternative: *deep-research* |
| Y14 | покажи, де покупцям найболючіше на шляху від пошуку до оплати і що ми з цим уже робимо | cjm-research |
| Y15 | забери правки з дошки карти шляху — команда додала болі | cjm-research |
| Y16 | опублікуй карту шляху першого замовлення на дошку для команди | cjm-research |
| Y17 | take the team's board edits back into the checkout journey map | cjm-research |
| Y18 | онови дошку мапи історій — команда переставила картки | roadmap-architect — NOT cjm-research |

### Group Z — Journey portfolio vs neighbours (added 2026-11-20, v4.9.0)

`cjm-research` mode `journey`, step J7, lists every journey map of a product and its hand CJM notes in one table, the ones that need attention first; a portfolio of projects, initiatives or epics is `roadmap-architect`'s, `project-planning`'s or `product-reporter`'s, «what needs my attention» across work is `focus-advisor`'s.

| # | Prompt | Expected skill |
|---|---|---|
| Z1 | покажи портфель шляхів продукту | cjm-research |
| Z2 | усі карти шляху продукту — які з них потребують уваги | cjm-research |
| Z3 | show the journey portfolio — which journeys need attention | cjm-research |
| Z4 | зведи всі наші карти шляху й ручні CJM в один список зі здоров'ям і датою рев'ю | cjm-research |
| Z5 | покажи портфель проєктів команди на наступні квартали | none or roadmap-architect or project-planning or quarterly-planning or product-reporter — NOT cjm-research |
| Z6 | портфель ініціатив і епіків — статус і що заблоковано | product-reporter or roadmap-architect — NOT cjm-research |
| Z7 | що потребує моєї уваги сьогодні — пошта, метрики, Jira | focus-advisor — NOT cjm-research |

### Group AA — Nested journey maps vs neighbours (added 2026-11-24, v4.10.0)

`cjm-research` mode `journey`, step J8, makes a child journey map for a step of a map, shows the tree of maps and rolls each child up onto its parent's step; breaking an epic into stories is `roadmap-architect`'s story map, a drawn hierarchy is `diagram-prototyper`'s, a goal cascade is `goal-setter`'s or `quarterly-planning`'s.

| # | Prompt | Expected skill |
|---|---|---|
| AA1 | зроби дочірню карту шляху для кроку «Оплата карткою» карти «Перше замовлення» | cjm-research |
| AA2 | розклади крок «Оплата» нашої карти шляху на окрему карту з власними етапами | cjm-research |
| AA3 | make a child journey map for the card-payment step of the first-order journey | cjm-research |
| AA4 | покажи дерево карт шляху продукту — корінь і всі вкладені карти | cjm-research |
| AA5 | розбий епік «Оплата» на дочірні історії на мапі історій | roadmap-architect — NOT cjm-research |
| AA6 | намалюй ієрархію екранів оплати як діаграму | diagram-prototyper — NOT cjm-research |
| AA7 | декомпозуй ціль кварталу на дочірні цілі команд | goal-setter or quarterly-planning — NOT cjm-research |

### Group AB — Editing the journey map on its page vs neighbours (added 2026-11-25, v4.12.0)

`cjm-research` mode `journey`, step J9, takes the edits made on the journey map's page — a file the page saved, or the text it copied — into the map through the board's preview; the board's edits alone are J6, a story map's edits are `roadmap-architect`'s, a page of a document or a ticket is not a journey map.

| # | Prompt | Expected skill |
|---|---|---|
| AB1 | забери правки зі сторінки карти шляху — ось файл від колеги | cjm-research |
| AB2 | колега відредагував карту шляху на сторінці й скинув мені текст правок, перенеси їх у карту | cjm-research |
| AB3 | take the edits from the journey map's page into the map | cjm-research |
| AB4 | ось правки зі сторінки карти «Перше замовлення»: {"kind": "journey-page-edits", …} | cjm-research |
| AB5 | забери правки команди з дошки мапи історій | roadmap-architect — NOT cjm-research |
| AB6 | відредагуй сторінку вимог у Confluence за цими правками | requirements-creator — NOT cjm-research |
| AB7 | перенеси правки з макета сторінки оформлення у Figma | design-bridge — NOT cjm-research |

### Group AC — Distill a wiki vs neighbours (added 2026-12-01, v4.17.0)

`knowledge-library` mode Distill reads a set of sources once and writes a wiki of them into the vault (`references/distill-protocol.md`); a question answered from the context is `context-navigator`, research on a new question is `product-research`, a stream of complaints is `feedback-triage`.

| # | Prompt | Expected skill |
|---|---|---|
| AC1 | зроби вікі з цих сторінок Confluence про оформлення замовлення | knowledge-library |
| AC2 | дистилюй простір команди в базу знань у моєму вейлті | knowledge-library |
| AC3 | distill this Drive folder into a wiki | knowledge-library |
| AC4 | онови вікі «Оформлення» — у просторі з'явились нові сторінки | knowledge-library |
| AC5 | що в моїх нотатках про конверсію оформлення? | context-navigator — NOT knowledge-library |
| AC6 | досліди, як конкуренти роблять оформлення замовлення | product-research — NOT knowledge-library |
| AC7 | розбери ці 300 скарг на оформлення по темах | feedback-triage — NOT knowledge-library |

### Group AD — The epic chain vs neighbours (added 2026-12-01, v4.19.0)

The epic chain (`references/epic-chain-protocol.md`): the description of an epic is `write-concept` subtype `epic`, the Epic in Jira, its page by the convention and the links are `roadmap-architect` `onboard`; tasks inside an Epic stay `task-creator`, a feature's requirements stay `requirements-creator`, the map of an epic's slices stays `roadmap-architect` `story-map`.

| # | Prompt | Expected skill |
|---|---|---|
| AD1 | опиши епік «Оплата для Zorg» і заведи його в Jira | write-concept |
| AD2 | describe the epic for Zorg payments | write-concept |
| AD3 | заведи епік у Jira зі сторінки епіка в Confluence | roadmap-architect |
| AD4 | зв'яжи сторінку епіка з Epic у Jira і постав мітку кварталу | roadmap-architect |
| AD5 | створи задачі FE і BE в епіку PROJ-1234 з вимог фічі | task-creator — NOT roadmap-architect |
| AD6 | напиши вимоги до фічі PROJ-1234.2 з епіка | requirements-creator — NOT write-concept |
| AD7 | побудуй мапу історій для епіка «Оплата для Zorg» | roadmap-architect — NOT write-concept |

### Group AE — The change sync vs neighbours (added 2026-12-01, v4.20.0)

The change sync (`references/change-sync-protocol.md`): carrying a change from a grooming, a discussion or a design into the requirements page and the feature's tasks is `requirements-creator` mode Sync; the first tasks of a feature stay `task-creator`, a quality review of the text stays `requirements-creator` Analyze & Improve, processing the meeting itself stays `meeting-processor`, a design review stays `design-bridge`.

| # | Prompt | Expected skill |
|---|---|---|
| AE1 | синхронізуй вимоги PROJ-1234.2 з підсумком грумінгу | requirements-creator |
| AE2 | після обговорення змінились FR 2 і FR 4 — онови вимоги і задачі | requirements-creator — NOT task-creator |
| AE3 | sync the spec and the Jira tasks with yesterday's design review | requirements-creator — NOT design-bridge |
| AE4 | створи задачі FE і BE з вимог фічі PROJ-1234.2 | task-creator — NOT requirements-creator |
| AE5 | перевір мою специфікацію на повноту | requirements-creator |
| AE6 | обробі запис грумінгу і витягни рішення | meeting-processor — NOT requirements-creator |
| AE7 | зроби дизайн-рев'ю макета картки товару у Figma | design-bridge — NOT requirements-creator |

### Group AF — Requirements coverage vs neighbours (added 2026-12-04, v4.24.0)

Requirements coverage (`references/change-sync-protocol.md` §11): which items of a requirements page have tasks and how far they are, and the trace of old tasks, is `requirements-creator` mode Coverage; creating tasks stays `task-creator`, a sprint or release report stays `product-reporter`.

| # | Prompt | Expected skill |
|---|---|---|
| AF1 | покажи покриття вимог PROJ-1234.2 задачами | requirements-creator |
| AF2 | які FR у фічі PROJ-1234.2 ще без задач у Jira | requirements-creator — NOT task-creator |
| AF3 | що з вимог PROJ-1234.2 уже зроблено, а що ще в роботі | requirements-creator — NOT product-reporter |
| AF4 | прив'яжи старі задачі фічі до номерів FR на сторінці вимог | requirements-creator — NOT task-creator |
| AF5 | створи задачі на FR 5 і FR 6 фічі PROJ-1234.2 | task-creator — NOT requirements-creator |
| AF6 | звіт: що виїхало в останньому релізі | product-reporter — NOT requirements-creator |
| AF7 | requirements coverage for the saved cards spec | requirements-creator |

### Group AG — Design changes from Figma vs neighbours (added 2026-12-04, v4.25.0)

A change in a Figma frame carried into the requirements and the tasks (`references/change-sync-protocol.md` §12) is `requirements-creator` mode Sync; reviewing or handing off the design itself stays `design-bridge`.

| # | Prompt | Expected skill |
|---|---|---|
| AG1 | що змінилось у макеті збережених карток — онови вимоги PROJ-1234.2 | requirements-creator — NOT design-bridge |
| AG2 | дизайнер поправив кадр у Figma, перенеси зміни у вимоги і задачі | requirements-creator — NOT design-bridge |
| AG3 | порівняй макет з тим, що було на передачі, і синхронізуй специфікацію | requirements-creator |
| AG4 | зроби дизайн-рев'ю макета збережених карток у Figma | design-bridge — NOT requirements-creator |
| AG5 | передай дизайн збережених карток у розробку | design-bridge — NOT requirements-creator |
| AG6 | sync the spec with what changed in the Figma frame | requirements-creator |
| AG7 | дизайнер змінив прототип в артефакті після грумінгу — онови вимоги | requirements-creator — NOT design-bridge (since v4.26.0) |
| AG8 | порівняй прототип-артефакт з вимогами фічі і скажи, що відстає | requirements-creator — NOT design-bridge (since v4.26.0) |

### Group AH — The hypothesis bank vs neighbours (added 2026-12-30, v4.30.0)

The bank of hypotheses (`references/hypothesis-bank-protocol.md`): what the team holds, what it decided and why, what a hypothesis became — is `hypothesis-bank`; generating hypotheses and scoring them stays `brainstorm-features`, a running test `experiment-tracker`, the full record of one decision `decision-log`, the research itself `product-research`.

| # | Prompt | Expected skill |
|---|---|---|
| AH1 | що в нас у банку гіпотез, які чекають рішення | hypothesis-bank |
| AH2 | занеси гіпотези з цього дослідження в беклог гіпотез | hypothesis-bank — NOT brainstorm-features |
| AH3 | пройдімось по гіпотезах: що беремо, що відкладаємо | hypothesis-bank — NOT decision-log |
| AH4 | цю гіпотезу не беремо, бо тест уже показав нуль | hypothesis-bank — NOT experiment-tracker |
| AH5 | чому ми відхилили гіпотезу про збережені картки | hypothesis-bank — NOT decision-log (the bank holds the reason; decision-log when the user names a decision record) |
| AH6 | онови статуси гіпотез за задачами в Jira | hypothesis-bank — NOT product-reporter |
| AH7 | запусти дослідження по гіпотезі H-014 | hypothesis-bank (chains the research skill) |
| AH8 | згенеруй гіпотези для сторінки оплати | brainstorm-features — NOT hypothesis-bank |
| AH9 | які A/B-тести зараз біжать | experiment-tracker — NOT hypothesis-bank |
| AH10 | зафіксуй рішення: відмовляємось від власного платіжного шлюзу | decision-log — NOT hypothesis-bank |
| AH11 | which hypotheses in the backlog still await a decision | hypothesis-bank |

## Results log

| Date | Runner | Group accuracies | Failures → action |
|------|--------|------------------|-------------------|
| 2026-07-03 | 2 independent agent runs (descriptions-only simulation), plugin v1.33.0 | A 100 / B 100 / C 100 / D 100 / E 100 / F 100 / G 95→100 | G8: both runs picked product-analysis over cjm-research — eval label was wrong (data-only phrase), fixed the expected column, no description change. 46/46 primary agreement between runs. Baseline recorded before the monolith refactor (v1.34.x). |
| 2026-07-04 | 2 independent agent runs, pre-release v1.36.0 | H 100 (14/14 both runs) | New lifecycle trio routes cleanly vs neighbors (H3→product-analysis, H5→requirements-creator, H11→product-research as expected). No description changes needed. |
| 2026-07-16 | 2 independent agent runs (descriptions-only simulation), pre-release v2.2.0 | A 100 / B 100 / C 100 / D 100 / E 100 / F 100 / G 100 / H 100 / I 100 / J 100 | None. 80/80 primary agreement between runs; J6 → clarifying question naming write-concept vs requirements-creator in both runs (borderline pass by the group's own definition). New Group I (Debate mode) and Group J (People contour + v2.1.1 guards) route cleanly on first run; the brainstorm-features description change (debate triggers + Do NOT use guard) did not regress Groups A/H. |
| 2026-07-29 | 2 independent agent runs (descriptions-only simulation), pre-release v2.4.0 | B 100 / E 100 / J 100 / K 100 | None. New Group K (team language + annotation) routes cleanly on first run: glossary/style → knowledge-library, setup phrasing → plugin-configurator, annotate → diagram-prototyper without stealing design-bridge hi-fi. Regression re-run limited to groups whose members' descriptions changed (B, E, J — knowledge-library + diagram-prototyper): no regressions. 36/36 phrases, full agreement between runs. |
| 2026-09-08 | **Codex CLI 0.153.2, live** (`codex exec`, the author's real configuration: 80 skills listed, ~190 chars shown per description), pre-release v3.0.0 — 3 full runs of 102 phrases | run 1 (descriptions rewritten, commands unguarded): overall 91.2 — A 88 / B 100 / C 100 / D 100 / E 100 / F 100 / G 80 / H 100 / I 100 / J 100 / K 92 / **L 44**. run 2 and run 3 (after fixes): **100 / 100 on every group, 102/102 identical answers between runs** | Run-1 failures: L1/L2/L6/L7/L9 and K4 — the five migrated commands are real skills in Codex with no `disable-model-invocation`, and their descriptions captured conversational status/config/terminology/write-gate phrases → every command description now opens with "Typed command … only — never for a conversational …" naming the owning skill. A1 (explicit CJM funnel → product-analysis), G3 (mail cue lost when the lead was trimmed), G7 (quick health glance) → three leads adjusted within the 190-char cut. L8 (`/grow-product-manager:status` typed) correctly routes to the command; L9 → none. |
| 2026-09-08 | **Claude Code 2.1.126, live** (`claude -p --plugin-dir <repo> --max-turns 1`, model claude-opus-4-7, 102 phrases, 4 shards) — replaces the earlier in-context simulation | A–K 100; L 8/9 → **effectively 100**: the one miss is L8 (`/grow-product-manager:status` → `none`), which is the correct Claude answer — a typed command with `disable-model-invocation` is executed by the host, not routed by the model, so "none" is what routing should say (in Codex the migrated command is a skill and `source-command-status` was correct there). J6 → write-concept. | None. Both hosts route the whole set on the v3.0.0 descriptions. |
| 2026-09-10 | **Claude Code, live** (`claude -p --plugin-dir <repo> --max-turns 1`, one run of the 8 Group M phrases), pre-release v3.1.0 | M 100 (8/8) | None. New Group M routes cleanly on first run: M1–M4 → flow-walkthrough (walk, real app on iPhone, cross-platform compare, adb setup); neighbours held — M5 → product-analysis, M6 → design-bridge, M7 → diagram-prototyper, M8 → cjm-research. Codex not re-run this version (drive levels there are `assumed`, see host-matrix). |
| 2026-09-11 | **Claude Code, live** (`claude -p --plugin-dir <repo> --max-turns 1`, Group N, 8 phrases), pre-release v3.2.0 | N 7/8 → **8/8** after one description fix | N4 «налаштуй тестові акаунти продавця і покупця» → flow-walkthrough on run 1 (its description mentioned test accounts, the configurator's did not name them). Fix: «додай/налаштуй тестові акаунти» added to plugin-configurator's UA keywords and a guard «declaring the accounts is plugin-configurator» to flow-walkthrough; re-run N1–N4 → 4/4. Also: host-smoke now counts the skill names the model lists (self-reported counts were 29/32/27 for 30 skills). |
| 2026-09-11 | **Claude Code, live** (`claude -p --plugin-dir <repo> --max-turns 1`, Group O, 8 phrases), pre-release v3.3.0 | O 7/8 → **8/8** after one fix | O8 «налаштуй карту конкурентів» → product-landscape on run 1 (its description opened with «карта конкурентів»). Fix: guard «setup of consent and category is plugin-configurator» in the description and a hand-over line in Step 1; re-run O1–O4 + O8 → 5/5. |
| 2026-09-25 | 2 independent agent runs (descriptions-only simulation over the 31 skill + 5 command descriptions), pre-release v3.4.0 | A 100 / B 100 / C 100 / D 100 / E 100 / F 100 / G 100 / H 100 / I 100 / J 100 / K 100 / L 100 / M 100 / N 100 / O 100 (both runs) | None. v3.4.0 changes no `description` (only the `version` field of every skill), so no live pass is required by the DoD; the simulation confirms the thin-core moves and the Step 0j block left routing untouched. |
| 2026-09-28 | **Claude Code, live** (`claude -p --plugin-dir <repo> --max-turns 1`, current default model), pre-release v3.5.0 — all 140 phrases once, then Groups K, L, N, O, R three times each (majority of 3) | A 8/8 · B 9/9 · C 9/9 · D 4/4 · E 5/5 · F 4/4 · G 10/10 · H 14/14 · I 8/8 · J 9/9 · K 13/13 · L 9/9 · M 8/8 · **N 7/8** · O 8/8 · **R 13/14** | **N8** «перевір мою специфікацію тестових акаунтів» → plugin-configurator 3/3 — reproduced on v3.4.0 `main` (3/3), so pre-existing drift, not a v3.5.0 regression; a description guard in plugin-configurator did not move it and was reverted; open for a follow-up. **R4** "wear the business owner hat and review last quarter's results" → 1/3, while the same task without the idiom and the «як власник бізнесу, …» / "as a business owner, …" forms route 3/3 — the "wear the … hat" idiom disturbs routing; role-profiles §4 now recommends the "as a …" form (no hat phrases in descriptions, by design). **R1** reworded (the first draft «подивись на цей roadmap як CPO» had no task and routed to none on `main` too). **L9** label widened: plugin-configurator now explains `/grow-product-manager:setup --write-gate off`, so routing there is correct. **J6**, **L8** = scorer artefacts (J6 → write-concept; L8 → none is the accepted Claude answer since 2026-09-08). |
| 2026-09-29 | **Claude Code, live** (`claude -p --plugin-dir <repo> --max-turns 1`), pre-release v3.6.0 — all 146 phrases once (misses and rate-limited rows re-run 3×, majority), then Groups B, C, F, G, J, R again after the description fixes | A 8/8 · B 9/9 · C 9/9 · D 4/4 · E 5/5 · F 4/4 · G 10/10 · H 14/14 · I 8/8 · J 9/9 · K 13/13 · L 9/9 · M 8/8 · **N 9/9** · O 8/8 · **R 19/20** | New rows R15 «дизайн-бриф …» → design-bridge, R19 «стратегічний меморандум …» → none, R20 «на чому фокусуватись у кварталі» → quarterly-planning on the first run: write-concept's description gained «дизайн-бриф», «стратегічний меморандум», «мемо рішення», «бізнес-кейс» and the EN forms, focus-advisor's gained «фокус кварталу» / «на чому фокусуватись у кварталі», product-reporter's «QBR», «звіт для борду», "board update" → 3/3 each; neighbours held (quarterly roadmap, decks). **N8** reworded to an unambiguous spec-review phrase (3/3 requirements-creator) and the original wording kept as **N9** accepting either skill — "my test-accounts specification" reads as the configured accounts. R4 is the known weak "wear the … hat" idiom. Seven first-run rows were API rate-limit errors, re-run clean. |
| 2026-09-29 | **Claude Code, live** (`claude -p --plugin-dir <repo> --max-turns 1`), pre-release v3.7.0 — Groups A, G, H, I once (42 phrases) | A 8/8 · G 10/10 · H 16/16 · I 8/8 | None. v3.7.0 changes no description; the new H15–H16 (revisit / "good call or lucky?") route to decision-log, so the resulting check needs no new mode (D25). |
| 2026-10-06 | **Claude Code, live** (`claude -p --plugin-dir <repo> --max-turns 1`), pre-release v3.8.0 — Groups A, B, E, G, H, I, M, O once (72 phrases) | A 8/8 · B 9/9 · E 5/5 · G 10/10 · H 16/16 · I 8/8 · M 8/8 · O 8/8 | None. v3.8.0 changes no description; the regression covers the groups whose skills gained evidence-class steps (design-bridge, diagram-prototyper, flow-walkthrough, product-landscape, knowledge-library). Runner note: a phrase with an apostrophe («рев'ю») breaks an `xargs` driver — use a Python driver. |
| 2026-10-06 | **Claude Code, live** (`claude -p --plugin-dir <repo> --max-turns 1`, run from a neutral directory, Python driver), pre-release v3.9.0 — all 165 phrases once, misses re-run 3× (majority), then Groups C, E, G, H, J, S again after two description fixes | A 8/8 · B 9/9 · C 9/9 · D 4/4 · E 5/5 · F 4/4 · G 10/10 · H 16/16 · I 8/8 · J 9/9 · K 13/13 · L 8/9 · M 8/8 · N 9/9 · O 8/8 · R 20/20 · S 16/16 | S14 «tag the first interviews myself, then synthesize» → none 3/3 and S15 "kill criteria for the quarter in our Q4 plan" → goal-setter 3/3 on the first pass: product-research and quarterly-planning descriptions gained those phrases; after the fix S14 3/3, S15 3/3 and C/E/G/H/J/S unchanged. L8 is the known `status` command row (explicit invocation only). N7 2/3 by majority (pre-existing). |
| 2026-10-08 | **Claude Code, live** (`claude -p --plugin-dir <repo> --max-turns 1`, neutral directory, Python driver, model claude-opus-5-5), pre-release v3.10.0 — all 179 phrases once; the 12 misses re-run 3× on v3.10.0 and 3× on v3.9.0 `main` in the same environment; Group T twice after one description fix. **Codex CLI 0.153.2, live** — Group T only | A 8/8 · B 9/9 · C 8/9 · D 4/4 · E 4/5 · F 4/4 · G 10/10 · H 16/16 · I 8/8 · J 8/9 · K 13/13 · L 8/9 · M 8/8 · N 9/9 (N7 2/3) · O 6/8 · R 16/20 · S 16/16 · **T 13/14 → 28/28** after the fix. Codex: T 12/14 on the first run, 22/28 after the fix | **T8** «підключи Obsidian-вейлт» was the one regression: plugin-configurator 3/3 on v3.9.0, another plugin's Obsidian skill 3/3 on v3.10.0 — context-connect's "team vault" wording pulled it away. Fix: the context-connect lead names "Not your Obsidian vault (plugin-configurator)" and carries «онови пакет з ядра» inside the visible cut → T 28/28 on Claude. Ten misses predate this release — they fail the same way on v3.9.0 `main` today: C6, J6, L8, O4, O8, R19 route to a neighbour inside the plugin (the default model changed since 2026-10-06); E2, R13, R15, R16 go to other plugins installed on the test machine (a UI-reference plugin the global instructions prefer, a design plugin, a design toolkit) → retune in v3.10.1. **Codex:** the author's configuration now lists 118 skills and shows about 55 characters per description (v3.0.0: 80 skills, about 190); T8 → context-connect there and in a lean run (43 skills, about 167 characters), which stopped at 15 of 28 answers on the account's usage limit. T4 went to a companion plugin for the same core while it was installed (uninstall it, CHANGELOG backwards compatibility); T11 → another installed plugin's metrics skill in the crowded configuration. |
| 2026-10-08 (2) | **Claude Code, live**, same driver and model, after a retune of six descriptions — all 179 phrases once, the disputed rows 3×, then one revert experiment | all 179: 168/179 (T 14/14, L 9/9, N 9/9, O 6/8, C 7/9, J 7/9, R 16/20, E 4/5). Disputed rows 3×: O4 3/3, C8 2/3, O5 2/3, J6 1/3, C6 0/3, J9 0/3, O8 0/3, R19 0/3, L8 0/3 | Kept: the configurator's description starts with «Configure the plugin and your Obsidian vault» and lists «підключи Obsidian-вейлт» — for Codex, where about 55 characters show; on Claude no group regressed (K 13/13, L, N, O as before, T 14/14). Reverted: guards in product-reporter (C6), roadmap-architect (R19), flow-walkthrough (O4), product-landscape (O8) and the requirements-creator keyword (J6) — the flow-walkthrough guard fixed O4 (0/3 → 3/3) but moved J9 to product-landscape (0/3), and the others changed nothing. With the revert, J9 1/3 (two answers to a UI-reference plugin), O5 3/3. The ten pre-existing misses stay open for the next PATCH. |
| 2026-10-08 (3) | **Claude Code, live** (`testing/trigger_claude.py`: a staged copy, a fictional context, no MCP servers, no write tools; model claude-opus-5-5), v3.10.1 — all 178 rows in both modes (as the host lists skills / every description visible); misses re-run 3×, scored by majority; the same rows on v3.10.0 and v3.9.0 in the same harness. **Codex CLI 0.153.2** — Group T ×2 | as listed: v3.10.0 169/178 → v3.10.1 177/178 (B7) → B 27/27 ×3 after one fix; J9 2/3, K8 2/3 · visible: 177/178 → 178/178 · v3.9.0 as listed, ×3: C6, J6, O4, O5, O8, R15, R16, R19, S10 fail by majority · Codex T: v3.10.0 25/28 → v3.10.1 28/28 over two runs (T4 2/2, T8 2/2) | Root cause of the drift: Claude Code's skill-listing budget (1% of the context window) — past it, the least-used skills are listed by name only; in this environment 16 of the 33 Grow PM skills had no description, the targets of 8 of the 10 old misses, so guards inside those descriptions could not work. Fix: the description diet (21,217 → 9,787 characters), the full triggers in each skill's `## Routing` section, validator check 12 caps (400 / 10,000). B7 went to a design toolkit's own skill once the listing freed room → «через мій дизайн-тулкіт» restored in design-bridge. L8 is scored on Codex only; E2 and R13 accept a Lazyweb skill (the user's own global rule) — neither needed it in this run. |
| 2026-10-22 | **Claude Code, live** (`testing/trigger_claude.py`, staged copy, fictional context, model claude-fable-5-1), pre-release v3.17.0 — Groups U, L, T on `main` (before, visible) and on the branch (after, both modes); L9 then 3× on both | before (`main`, visible): U 6/8 · L 9/9 · T 14/14; after: visible U 8/8 · L 8/9 · T 14/14, real U 8/8 · L 8/9 · T 14/14; after the Task 2 review (description re-cut, U10 added): visible U 9/9 · L 9/9 · T 14/14, real U 9/9 · L 8/9 · T 14/14 | Before: U3 «де в моїх нотатках ми обговорювали…» → decision-log, U4 «search my notes for…» → knowledge-library — fixed by context-navigator 0.3.0 (your whole context). L9 «вимкни підтвердження перед записом у Confluence» → the host's own `update-config` skill: 0/3 on `main`, 1/3 on the branch — a collision with a host skill that predates this release, not caused by it (follow-up: L9's expected column or plugin-configurator's guard). |
| 2026-10-22 (2) | **Codex CLI 0.153.2, live** (`testing/trigger_codex.py`, the author's configuration) and **Claude Code** again, pre-release v3.17.0 — Groups L, U, T on the branch; the misses on `main` too (a temporary worktree of `main`, the branch's phrases), 2× each | Codex branch: 28/34 (L6, L7, U8 miss on `main` too; L8, U9 are the right command under Codex's name `source-command-…`); T13 «які джерела маємо по чекауту» → context-navigator on the branch 0/2, knowledge-library on `main` 2/2. After the guard fix: Claude visible and real U 9/9 · T 14/14 · L 8/9 (L9 as before); Codex stopped at its usage limit after L and T1–T4 (L as before) | T13 regression on Codex: the navigator's guard now names «які джерела маємо» within the 190 characters Codex shows — **re-run T13 and Group U on Codex before the merge**. L6/L7 (commands auto-routed on Codex), U8 (the user's own `lazyweb-quick-search`) and the runner's `source-command-` naming predate this release. |
| 2026-10-22 (3) | **Claude Code, live** (`testing/trigger_claude.py`), pre-release v3.17.0, after `knowledge-library` 0.9.2 («які джерела маємо» moved into its first 190 characters) and the navigator's guard without the quoted phrase — Groups E, H, J, K, L, O, T, U in both modes | visible and real: E 5/5 · H 16/16 · J 9/9 · K 13/13 · L 8/9 · O 8/8 · T 14/14 · U 9/9 | L9 as before (the host's `update-config`). Codex 19:16 run before this change: T13 0/2 still, U1–U4 ✓, then the usage limit. |
| 2026-10-22 (4) | **Codex CLI 0.153.2, live**, after `knowledge-library` 0.9.2 — T13 3×, Groups U and T once, the library rows E3, E4, K1–K6, T5, U7; K1–K6 2× on `main` (v3.16.2, a temporary worktree) | T13 2/3 → knowledge-library (and ✓ in the U+T run); U+T 22/24 (U8 → the user's `lazyweb-quick-search`, U9 = the `find` command under Codex's name); E3, E4, T5, U7 ✓; K1–K6 ✗ — and 0/12 on `main` too | Group K on Codex predates this release (glossary and style phrases go to context-navigator, context-connect, the glossary-lint command or another plugin's template-creator) — follow-up: knowledge-library's glossary/style triggers inside its first 190 characters. |
| (fill after each run) | | | |
| 2026-10-22 (5) | **Claude Code, live** (`testing/trigger_claude.py`, staged copy, fictional context, model claude-fable-5-1), pre-release v3.18.0 — Groups U, L, T on the branch, both modes | visible and real: U 11/11 · L 8/9 · T 14/14 | U11 «хто такий …», U12 «що таке PROJ-…» → context-navigator (new). L9 → the host's `update-config` as before (predates this release). |
| 2026-10-22 (6) | **Codex CLI 0.153.2, live** (`testing/trigger_codex.py`), pre-release v3.18.0 — Groups L, U, T on the branch; L5 and T8 2× on the branch and on `main` (v3.17.0, a temporary worktree) | branch 29/36; L5/T8 again: branch 3/4 (L5 → none once), `main` 4/4 | U11, U12 ✓. L6, L7, U8 miss as on `main` before; L8, U9 are the right command under Codex's name `source-command-…`. L5 (`none` once) and T8 (→ context-connect once in the full run) are noise: the branch changes no skill description, and Codex routes on descriptions. |
| 2026-10-30 | **Claude Code, live** (`testing/trigger_claude.py`, staged copy of `a46196f`, fictional context, model claude-opus-5-5), pre-release v4.2.0 — Group V and the library rows E3, E4, T5, T13, U7, both modes | visible 13/13 · real 12/13 | V5 «поділитися моїми інструментами з командою» → context-connect in `real` only — a visibility miss (in `visible` it routes to knowledge-library); the sources rows stay with knowledge-library. Codex not run: the user's Codex config does not load (`mcp_servers.lazyweb`). |
| 2026-11-06 | **Claude Code, live** (`testing/trigger_claude.py`, staged copy of `dc486b2`, fictional context, model claude-opus-5-5), pre-release v4.4.0 — T15–T18 in both modes | real T 4/4 · visible T 4/4 | None — T15–T17 → context-connect, T18 → context-navigator. |
| 2026-11-10 | **Claude Code, live** (`testing/trigger_claude.py`, staged working tree of `feature/frameworks-v4.6.0` after task 5, fictional context, model claude-opus-5-5), pre-release v4.6.0 — Groups X (new) and C (the roadmap trio, roadmap-architect's description changed) in both modes; the miss re-run 3× in both | real C 9/9 · X 9/9 · visible C 9/9 · X 8/9 → X8 2/3 by majority (real 3/3) | X8 «намалюй дошку з блок-схемою процесу повернення товару» → another plugin's Figma diagram skill once in `visible` and once in the re-run — never roadmap-architect, the boundary this group guards. X1–X5 → roadmap-architect (build, slice, refresh, tree), X6 → project-planning, X7 → task-creator, X9 → cjm-research. Codex not run (Miro on Codex not measured; acceptance runs the map there by hand). |
| 2026-11-10 (2) | **Claude Code, live** (same harness and model), after review 2 — the new rows X10–X12 without the neighbours' own keywords, 3× each in both modes | real X10 0/3 → `none` 3/3 · X11 3/3 · X12 3/3; visible the same | X10 «зроби дошку в Miro для ретро команди» → `none` 3/3 in both modes: no skill of the plugin owns a retro board, so the expected column now accepts `none`; the row guards the boundary — never roadmap-architect — and it held. X11 «намалюй шлях покупця…» → diagram-prototyper, X12 «що з мапи історій беремо в план на Q1…» → quarterly-planning. |
| 2026-11-16 | **Claude Code, live** (`testing/trigger_claude.py`, model claude-opus-5-5), pre-release v4.7.0 — Group Y in `real` and `visible` modes, then the 11 rows that name cjm-research or a funnel (A1, A2, A5, A8, G8, G10, M8, R14, W5, X9, X11) on the branch and on `main` | Y 10/10 real · 10/10 visible; regression 11/11 on the branch, 11/11 on `main` | None. cjm-research's description changed (the journey map, «карта шляху»); the neighbours held — Y7 → product-analysis, Y8 → roadmap-architect, Y9 → diagram-prototyper, Y10 → brainstorm-features. |
| 2026-11-16 (2) | **Claude Code, live**, same harness and model, after review 2 — the new rows Y11–Y14 (the nearest neighbours: flow-walkthrough, feedback-triage, product-research, and a journey request without the keyword) and M1, N2 (the rows «карта шляху» could pull) | real: M1, N2, Y11, Y12, Y14 ✅; Y13 1/4 (3 to another installed plugin's research skill). visible: Y11, Y12, Y14 ✅; Y13 3/4 | Y13 never went to cjm-research — the boundary it tests holds; on the crowded `real` listing a generic «огляд практик» goes to another plugin's research skill, the same class as E2/R13 (2026-10-08). The row accepts that alternative. |
| 2026-11-17 | **Claude Code, live** (`python3 testing/trigger_claude.py --groups Y`, mode `real`, model claude-opus-5-5), pre-release v4.8.0 — Group Y once (18 phrases) | Y 18/18 | None. The new Y15–Y17 («забери правки з дошки карти шляху», «опублікуй карту шляху … на дошку», the English take-back) route to cjm-research with its description unchanged — the phrases live in `## Routing`; Y18 «онови дошку мапи історій» stays roadmap-architect; Y1–Y14 unchanged (Y13 → the accepted deep-research alternative). |
| 2026-11-20 | **Claude Code, live** (`python3 testing/trigger_claude.py --groups Z`, mode `real`, model claude-opus-5-5), pre-release v4.9.0 — Group Z once (7 phrases) | Z 7/7 | None. Z1–Z4 («покажи портфель шляхів», «усі карти шляху продукту — які потребують уваги», the English portfolio, «зведи всі карти шляху й ручні CJM») route to cjm-research with its description unchanged — the phrases live in `## Routing`; the neighbours held — Z5 «портфель проєктів» → project-planning, Z6 «портфель ініціатив і епіків» → product-reporter, Z7 «що потребує моєї уваги сьогодні» → focus-advisor. |
| 2026-11-24 | **Claude Code, live** (`python3 testing/trigger_claude.py --groups AA`, mode `real`, the working tree of `feature/frameworks-v4.10.0` after task 6, model claude-fable-5-2), pre-release v4.10.0 — Group AA once (7 phrases) | AA 7/7 | None. AA1–AA4 («дочірня карта для кроку … карти …», «розклади крок на окрему карту», the English child map, «дерево карт шляху») route to cjm-research with its description unchanged — the phrases live in `## Routing`; the neighbours held — AA5 «дочірні історії на мапі історій» → roadmap-architect, AA6 «ієрархія екранів як діаграма» → diagram-prototyper, AA7 «дочірні цілі команд» → goal-setter. |
| 2026-11-26 | **Claude Code 2.1.332, live** (`python3 testing/trigger_claude.py --groups X`, modes `real` and `visible`, the working tree of `claude/project-thread-ksc61v` with `board-layout`), pre-release v4.11.2 — Group X once per mode (14 phrases) | X 14/14 (real), 14/14 (visible) | None. X13 «опублікуй мапу історій на дошку Claude» and X14 «мапа історій без Miro» → roadmap-architect; the neighbours held (X6 project-planning, X7 task-creator, X8/X10/X11 diagram-prototyper, X9 cjm-research, X12 quarterly-planning). |
| 2026-12-02 | **Claude Code 2.1.334, live, cloud container** (`python3 testing/trigger_claude.py`, model claude-fable-5-2), pre-release v4.21.0 — all 284 phrases in the new mode `names` on `main` (v4.20.0) and on the branch, and in `visible` on the branch; misses re-run 3× on both, scored by majority | names: `main` 224/284 (AD 2/7) → branch 277/284 (AD 7/7) · visible 284/284 · real (this container lists every description): AD 14/14 on `main` | The routing line of the SessionStart digest (`references/routing-map.md`) moved 56 phrases in `names`. Left in `names`: L5, O4, O8, R4 (fail the same on `main`), L11, S10, T1 (flip between runs on both; L11 3/3 and T1 3/3 after the last two entries). Phrases the first drafts of the map broke and the final map fixed: E1, J9, O5, U8, AC6 («досліди конкурентів» → product-landscape: its entry now says «не їхні рішення»), G8, K8, R16, T18, H13. After the last two entries only Group K ran (13/13 both modes) before the account's usage limit; the full run on the final map and `real` on the Mac are left (TC-route-4210-final-mac, TC-route-4210-real-mac). |
| 2026-12-02 (2) | **Claude Code, live, the maintainer's Mac** (`python3 testing/trigger_claude.py --mode real --groups AD --repeat 3`, model claude-opus-5-5: the account's Fable limit was spent), v4.21.0 at 339d9c5 and `main` d833eca | AD real: branch 21/21 · `main` 9/21 | On `main` AD1–AD3 and AD7 go to task-creator 3/3 each — the gap of v4.19.0 reproduced on this model; on the branch every row 3/3. |
| 2026-12-02 (3) | **Claude Code, live, the Mac at 339d9c5, then the cloud after the fix** (`trigger_claude.py`, model claude-opus-5-5), v4.21.0 — all 284 phrases in `names` and `visible` on the branch and `main`; misses re-run 3× | Mac: names branch 274/284 · `main` 207/284; visible branch 281/284. Cloud after the fix: E, H, J, L, N, O, R, S, T, U, V, Y, AC, AD in both modes | The map broke three phrases by majority: S5 «AI feature spec …» → write-concept, R8 «яка моя роль у плагіні» → context-navigator (names), N7 «підготуй мене до 1-1 з продавцем» → product-research (visible, 1/3 against 3/3 on `main`). Fix: requirements-creator names an AI feature's spec, plugin-configurator «моя роль у ньому», product-research «інтерв'ю з користувачами» → each 3/3. Removing «дизайн-бриф» from write-concept to make room sent R15 to design-bridge; restored. Left, the same on `main`: L5, O4, O8, R4, R20, U12 (names), S10 (visible), K8, AB7 (Mac visible; AB7 to other installed plugins). |
| 2026-12-04 | `testing/trigger_claude.py --groups AF`, Mac, claude-fable-5-2, pre-release v4.24.0 (9f2e2df) | AF visible 7/7, real 7/7 | None. AF1–AF4 and AF7 → requirements-creator, AF5 → task-creator, AF6 → product-reporter; no routing-map entry needed. |
| 2026-12-04 | `testing/trigger_claude.py --groups AG`, Mac, claude-fable-5-2, pre-release v4.25.0 (5692bd6) | AG visible 5/6, real 5/6 | AG3 «порівняй макет з тим, що було на передачі, і синхронізуй специфікацію» → design-bridge in both modes: the descriptions, not the names. requirements-creator's description gets «синхронізуй вимоги з макетом», design-bridge's its boundary «nor syncing a spec to the design»; both Routing sections carry the phrase (f5f73ad). |
| 2026-12-04 | `testing/trigger_claude.py --groups AG,AE`, Mac, claude-fable-5-2, pre-release v4.25.0 (f5f73ad) | AG visible 6/6, real 6/6; AE 7/7, 7/7 | None. AG3 → requirements-creator; the neighbours of Group AE unchanged; no routing-map entry needed. |
| 2026-12-04 | `testing/trigger_claude.py --groups AG,AE`, Mac, pre-release v4.26.0 (2c039c5) | AG+AE visible 15/15, real 15/15 | None. AG7, AG8 (a prototype artifact) → requirements-creator; descriptions unchanged. |

## Maintenance

- New collision discovered in real use → add 2–3 rows to the relevant group (or a new group), then fix descriptions.
- Keep phrases realistic (copy from actual user requests where possible), mixed UA/EN like real usage.
- This file is part of the release definition-of-done for any description-touching release.

> **Log status (2026-07-15).** The last recorded run is 2026-07-04 (pre-v1.36.0). v2.0.0 added
> 6 skills, v2.0.1 rewrote all 29 descriptions, and v2.1.1 changed the routing-relevant guards
> below — none of it is logged here, so the DoD above has been asserted rather than met. The
> next description-touching release must run the groups and add a row, and the run needs a new
> group for the People contour (one-on-one vs meeting-processor, performance-review vs
> product-reporter member-review) plus the v2.1.1 guards: write-concept vs requirements-creator
> ("describe a feature" / "описати фічу"), product-research vs knowledge-library (library lookup).

> **Update (2026-07-16, v2.2.0).** Addressed: Group I (Debate mode vs meeting-processor / decision-log / standard brainstorm) and Group J (People contour + the v2.1.1 guards) added; the descriptions-only simulation run over all groups is recorded in the Results log.
