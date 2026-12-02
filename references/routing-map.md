# Routing map — the words that route to a skill whose name does not say them (since v4.21.0)

A host with many skills cuts its skill listing: Claude Code shows the least-used skills **by name only** once the listing passes its budget, and Codex shortens every description to fit one shared budget (`host-profiles.md` §7). The model then routes on the name, and a name like `task-creator` wins «заведи епік у Jira» over `roadmap-architect`, whose description it cannot see. On a machine with many plugins, Group AD passed 9 runs of 21, the epic phrases going to `task-creator` (2026-12-01) — and no guard in `task-creator`'s own description moved it, because the description it would have to beat was not shown.

The SessionStart digest therefore carries **one routing line** built from the block below (`scripts/session_start.py`, `routing_line`). The digest is in context on every host that runs the plugin's hooks, whatever the listing shows, so the line reaches the model when the descriptions do not. It is printed whether or not `local-context.md` is found.

## What belongs here

- **Only a skill whose name misleads** — the words users say for it are not in its name, or its name claims the words of a neighbour. A skill whose name says what it does (`decision-log`, `one-on-one`, `sprint-planning`) has no entry.
- **The discriminating words, not the full trigger list.** The full list stays in each skill's `## Routing` section; the description stays the first signal where it is shown. An entry is a skill name, a dash and a few phrases in the user's languages, separated by commas.
- **A measured reason.** An entry is added when a phrase misroutes in `testing/trigger_claude.py --mode names` (every skill by name only) and the entry fixes it; the result goes to `testing/trigger-evals.md` → Results log.
- **Within 1,700 characters in all** (validator check 35): the line is read in every session, on every host, by every skill.

The line never names a person, a product, a team, a URL or an id — the digest is header only (`session_start.py`).

## The map

<!-- routing-map:begin -->
- write-concept — концепт, PRD, «опиши фічу», «опиши епік» / describe the epic, дизайн-бриф, меморандум, бізнес-кейс
- roadmap-architect — «заведи епік у Jira», сторінка епіка ↔ Epic, мітки, структура епіків, мапа історій / story map
- requirements-creator — вимоги з номерами FR, специфікація A/B-тесту чи AI-фічі, «синхронізуй вимоги й задачі»
- task-creator — лише задачі FE/BE у наявному Epic, ніколи сам епік
- project-planning — скільки займе, критичний шлях, roadmap проєкту
- quarterly-planning — план кварталу з capacity, plan-vs-actual
- product-reporter — звіт, що виїхало в реліз, хто що закрив у Jira
- focus-advisor — на чому фокус, ранковий бриф, розбери пошту, «чи все ок з метриками», де великі можливості
- product-analysis — аналіз воронки й метрик проти baseline, результати A/B-тесту, дашборд
- cjm-research — CJM, health-check воронки з гіпотезами, карта шляху
- product-research — план дослідження, «досліди, як конкуренти зробили…», бенчмарки, огляд практик, синтез інтерв'ю з користувачами
- product-landscape — реєстр конкурентів, не їхні рішення
- knowledge-library — джерела, вікі з них, глосарій («як ми називаємо»), стиль письма, мої інструменти
- context-connect — «підключи мене до спільного ядра чи вейлта команди», «онови мій пакет з ядра»
- context-navigator — «знайди в контексті» чи в ядрі, «що ти про мене знаєш», хто за що відповідає
- plugin-configurator — конфігурація плагіна, моя роль у ньому, Obsidian-вейлт, тестові акаунти
- design-bridge — дека / deck, hi-fi, design handoff, дизайн-рев'ю у Figma
- brainstorm-features — згенеруй гіпотези чи фічі, ICE, дебати ролей
- diagram-prototyper — діаграма, вайрфрейм, анотуй скріншот маркерами
<!-- routing-map:end -->
