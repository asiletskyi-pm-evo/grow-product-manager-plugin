---
name: one-on-one
version: 0.3.0
description: Prepare and analyze 1-1s — a meeting for and about the person — agenda, NVC feedback, burnout signals. Not status meetings (meeting-processor), not a formal review (performance-review). UA — «підготуй мене до 1-1», «розбери 1-1», «з ким давно не було 1-1». EN — "prepare for a 1-1".
---

# One-on-One

> **Path rule.** A bare `references/<file>.md` in this file is read from this skill's own `references/` if the file exists there, otherwise from the **shared** `references/` at the plugin root. Resolve the root as `${PLUGIN_ROOT}`, else `${CLAUDE_PLUGIN_ROOT}`, else the directory that contains `skills/`, found by walking up from this folder (`references/host-profiles.md` §6). Never continue without a protocol named here.

A 1-1 is a regular manager↔person meeting for **feedback, the person's problems, and trust** — a meeting *for the person and about the person*, shifting from the "manager-subordinate" vertical to a "human-human" horizontal. The most common mistake is treating it as a task/status meeting (that's a separate sync). **The manager prepares** and **the manager writes the follow-up** (a sign of care — the person shouldn't have to).

## Prerequisites
- `references/local-context-protocol.md` — Step 0. Context: `user.language`, calendar integration.
- `references/people-context-protocol.md` — **Step P** (load/create profile; write 1-1 log, signals, D-type transitions).
- `references/people-frameworks.md` — D1–D4 (tone), NVC feedback, "Did you tell them yourself?", cognitive vs emotional empathy.
- `references/communication-frameworks.md` — ARCV follow-up standard.
- `references/goal-frameworks.md` — align personal goals; chain to goal-setter.
- `references/integration-strategy.md` — Fireflies (transcripts), Calendar (cadence/scheduling).
- `references/template-protocol.md` — **Step T** (`one-on-one-notes`, `followup-arcv` templates).
- `references/data-policy.md` — 1-1 notes are People-data (local/vault only).
- `references/self-improvement.md`.
- `references/growth-block-protocol.md` — **Step G**, only when the 1-1 is the user's own with their manager: the growth block of their own `local-context.md` (since v4.22.0).

## Modes

| Mode | Trigger | What it does |
|------|---------|--------------|
| `prepare` (default) | "підготуватись до 1-1", "1-1 with <person>" | Build the agenda from the profile + the 6-stage structure + tailored questions + NVC feedback drafts. |
| `analyze` | "розбери 1-1", transcript/notes provided | Extract signals, write the ARCV follow-up, update the profile, chain if needed. |
| `coverage` | "з ким давно не було 1-1" | Who among direct reports is overdue (also the headless payload). |

## The 1-1 is NOT
A task/status meeting, a goals-planning meeting, or a hybrid of all three in one hour; a meeting with a third person present (unannounced); a rushed <30-min session. Each meeting type has its own purpose — keep the 1-1 for the person.

## Pipeline

### Step 0 — Local context
Per `local-context-protocol.md`.

> **Judgment contract (Step 0j).** Per `references/local-context-protocol.md` Step 0j and `references/pm-mental-model.md`: note this run's
> judgment points (score, rank, verdict, priority, ship/kill, debate question) internally, with no output. A principle acts only through
> a step that implements it — until one exists here, this skill's questions, gates and output stay exactly as they are.

### Step P — Person context
Per `people-context-protocol.md`. Find the person first (`references/people-context-protocol.md` → Find a person, since v3.19.0: `ctx entity --q-stdin --kind person --skill one-on-one` (`<e-mail or name>` on stdin, one per line — `references/search-protocol.md` §3a); several → ask, never pick); their profile is the `people_dir` card of that entity. Load the profile: `d_type`, active goals, `one_on_one` history + last follow-up, `gtd_index` trend, `signals`. If no profile — offer to create one.

### Step G — Your own 1-1 (since v4.22.0)
Only when the user prepares **their own** 1-1 with their manager — then the user is the person of this meeting. Read the growth block per `references/growth-block-protocol.md` §3 and offer its «Для 1-1» points and quests at work as the user's own topics of stage 2 (§4). A 1-1 with a report never reads it. No block → nothing is said about it.

### Step T — Template resolution
Per `template-protocol.md`: `artifact_type: one-on-one-notes` for prepare/analyze notes, `followup-arcv` for the actionable follow-up. Resolve the built-in templates; escape hatch "no template" uses the internal structure.

### Mode: prepare
Build an agenda around the **six stages**:
1. **Intro** — start from the last follow-up's action items. For guarded people use the **seven "how" questions**: (1) How are you? (2) How was this month? (3) How do you rate your own results (a 10-scale is easiest)? (4) …the team's results? (5) …your development here? (6) How would you *like* to develop? (7) How is it working with me? For quiet people, the manager shares about themself first to lower the distance.
2. **The person's questions** — the person is the main character; they raise what's uncomfortable to say publicly. "Too much about the person, too little about the work" is correct here.
3. **The manager's questions** — genuine interest in how they're doing + work effectiveness (positive feedback and constructive critique), align personal goals with company goals. **Not** specific tasks.
4. **Follow-up** — the manager writes it (see analyze).
5. **Schedule the next** — weekly / biweekly / at least monthly; Friday is recommended. Reschedule, never cancel.
6. **Thanks** — build a culture of gratitude.

Draft 3–5 **personalized questions** from the profile (recent wins, open action items, D-type, career signals) and, where a difficult topic exists, an **NVC feedback draft** ("When [fact], I feel [feeling], because [need]; could you [request]?"). Tune depth to `d_type`. Present the agenda as talking-points (not a rigid script). Remind the PM to block time *after* the meeting to process it.

### Mode: analyze
Input: a Fireflies transcript (via `integration-strategy.md`) or notes.
1. **Signals** — motivation, burnout/overload, conflict, career expectations, life stressors. Separate **facts from assumptions** (a guess is not a fact). If the person complained about a colleague → apply "**Did you tell them yourself?**" (route to a direct conversation, don't relay).
2. **Two note types:** an **ARCV Actionable Follow-up** (numbered actions, one responsible each, active verbs, Clearly-check; the manager writes it) and **plain notes** (observations/facts about the person).
3. **Profile update (Step P):** append the 1-1 log entry + follow-up ref, update `signals`, record any `d_type` transition. Gated show-before-save; **stays local/vault**.
4. **Chain if warranted:** → `decision-log` (if an important agreement was reached) · → `goal-setter` (revise goals) · → `performance-review` (if a review is due) · → `task-creator` (only genuine action items, and only if the person owns them — a 1-1 is not a task meeting).

### Mode: coverage / Headless
Contract (analogous to experiment-tracker stale-check): `mode=coverage headless=true` → no questions → list direct reports **not "touched" in > N weeks** (default: monthly for newer people, quarterly for >1-year trusted; overridable per profile), with a suggested Friday slot, or "everyone covered". Offer to create a weekly schedule — a recurring run where the host has SCHEDULE `local` (person profiles never leave the machine), otherwise one line on where to create it (`references/native-surfaces.md` §4–§5).

### Step V — Vault Save
1-1 notes and follow-ups save to `People/1-1/…` **locally/vault only** — never Confluence (data-policy).

## Quality standards
- A 1-1 is about the person, not tasks; if it drifts to task-tracking, name it and redirect.
- The manager prepares and writes the follow-up; the follow-up is ARCV-compliant.
- Signals are separated into facts vs assumptions; colleague complaints route via "Did you tell them yourself?".
- Feedback is NVC (facts, not personal traits); prefer cognitive empathy to avoid burnout.
- Cadence: touch every direct report within a month; reschedule, never cancel.
- People-data locality: notes never leave the vault/local.
- The growth block is read only for the user's own 1-1, never for a report's (`growth-block-protocol.md` §2).
- Language — `user.language`.

## Skill chaining
← `meeting-processor` (detects a 1-1 → redirects here) · → `decision-log` · → `goal-setter` · → `performance-review` · → `task-creator` (owned action items) · → a scheduled run (SCHEDULE `local`, weekly coverage check).

## Example dialogues
- *"Підготуй мене до 1-1 з Олексієм"* → Step P (D2, GTD dipped last sprint, overload signal) → agenda with the seven "how" questions, a burnout-check block, and an NVC draft about two missed deadlines → reminder to book post-meeting processing time.
- *"Ось транскрипт 1-1, розбери"* → signals (wants mentoring role; friction with a QA colleague) → applies "Did you tell them yourself?" on the QA friction → ARCV follow-up (manager-owned) → updates profile signals, offers to chain to goal-setter.
- *"З ким я давно не бачився один-на-один?"* → coverage list: "Maria — 6 weeks (overdue), Ivan — 3 weeks" → offers Friday slots.

**End of run — no deltas (since v3.21.0).** This skill proposes nothing to the inbox: its context lives in person profiles, which never go through it (`references/context-protocol.md` §5i).

## Routing

The `description` above is short on purpose: a host with many skills shows only part of the skill listing, or skill names alone (`references/host-profiles.md` §7). The full set of phrases and boundaries that route here, as the description carried them up to v3.10.0:

> Prepare and analyze 1-1s — a meeting for and about the person — agenda, NVC feedback, burnout signals. Not status meetings (meeting-processor), not a formal review (performance-review). UA — «підготуй мене до 1-1», «розбери 1-1», «з ким давно не було 1-1». EN — "prepare for a 1-1", "1-1 with <person>", "analyze this 1-1", "who haven't I had a 1-1 with", "questions for a 1-1". Also UA — «нотатки 1-1», «питання для 1-1», «сигнали по вигоранню». Returns an ARCV follow-up and a profile update. Do NOT use to set goals (goal-setter). meeting-processor detects a 1-1 and redirects here.
