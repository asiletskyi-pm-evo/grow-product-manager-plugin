# Answer evals — how right and how dear an answer is (since v4.18.0)

Purpose: measure the **answer**, not the route to it. `trigger-evals.md` checks that the right skill fired. `search_agent_eval.py` checks that the search took the right note. `output-evals.md` scores an artifact against its rubric. None of them asks the two questions a PM asks of a knowledge base:

1. **Is the answer right?** It must say what the sources say, cite one of them, keep a disagreement as two values, and say «нічого» when the base holds nothing.
2. **What did it cost?** How much the agent had to read to answer.

This file measures both for two arms on the same questions:

- **base** — the answer from the user's base. On the fixture, that is the wiki `ctx vault wiki` writes (Distill, `references/distill-protocol.md`).
- **raw** — the answer from the raw documents that wiki was distilled from.

The idea comes from Anthropic's `managed-agents/knowledge-wiki` example, which compares its wiki against the raw corpus on accuracy and token cost. Here the same comparison runs in a Claude Code session, on files, with no outside service. Not shipped to users: `testing/` stays out of the registry copy.

## The golden set — `answer-golden/1`

A YAML file with two lists (read by `ctx_common.read_yaml_records`):

```yaml
schema: answer-golden/1
sources:
  - id: S1
    ref: "raw/<document>.md"
questions:
  - q: "<a question as a PM would ask it>"
    class: <fact | number | history | conflict | link | term | decision | empty>
    must: ["<point>", "<spelling>|<another spelling>"]
    must_not: ["<a statement that makes the answer wrong>"]
    sources: [S1]
    added: YYYY-MM-DD
```

The fixture names its classes in Ukrainian (`факт`, `число`, `історія`, `суперечність`, `зв'язок`, `термін`, `рішення`); the empty class must be spelled `порожній`, the only class the harness reads.

- **`must`** — every point must be in the answer. `|` separates the spellings of one point.
  - Matching ignores case and spaces.
  - A decimal comma reads as a dot.
  - A number never matches inside a longer one: `4%` is not found in `3.4%` or `14%`.
  - A stem such as `реєстрац` matches every ending of the word.
- **`must_not`** — a statement that makes the answer wrong, such as a superseded value given as current or a guess.
- **`sources`** — a right answer cites one of them. It may cite the id, the ref, or the document's title as the wiki writes it (`[<title>|<day>]`).
- **The empty class.** A row of class `порожній` has no `must` and no `sources`. It is clean only when the answer says «нічого» (`"nothing": true`).

The fixture set is `testing/fixtures/answers/golden.yaml`. It holds 9 questions over a fictional Zorg corpus of 6 documents (`raw/`) and the rows file `wiki-rows.json` that distils them. The questions cover a fact, a number, a value replaced by a later one, a disagreement between two sources on the same basis, a two-hop link, a term, a decision's reason, and two questions nothing answers.

## How to run

1. **Build the arms.** Run `python3 testing/answer_eval.py build --out <scratch>`.
   - It writes `<scratch>/raw/` and a scratch HOME and vault with the wiki in `Notes/Wiki/Zorg checkout/`.
   - It also writes `<scratch>/arms.json` with each arm's root and, for the base arm, the `--home` and `--context` that `ctx` needs.
2. **Prepare the questions.** Run `python3 testing/answer_eval.py prepare --golden <set> --out <scratch>/q`. The batches hold the questions alone.
3. **Answer.** Run one answering agent per arm and batch, each with a fresh context and the brief of its arm below. Never give an agent the golden set. Run the two arms on the same model, and record the host and the model.
4. **Record the cost** of each answer in its file:
   - `calls`: the agent's tool calls.
   - `tokens`: the subagent's usage, where the host reports it.
   - `extra_chars`: the length of every search list and grep output the agent read.

   The files it read go in `read`. The harness measures those files itself and never takes the agent's word for their size.
5. **Score.** Run `python3 testing/answer_eval.py score --golden <set> --arm base <answers-base> <base root> --arm raw <answers-raw> <raw root>`.
   - It prints the two arms side by side, by class, and the cost ratio.
   - `--json` adds a line per question.
6. **Judge the misses.** A row marked not right only because the answer says the point in other words goes to an LM judge, which gets the question, the points and the answer. The judge's verdict goes into that answer as `judge_ok`. Report `correct` (strict) and `judged` (after the judge) both, as the search acceptance does.
7. **Run twice and report the range.** The model is not deterministic.

**On a real corpus**, run the same harness on a scratch copy.
- Distill the copy's sources into a wiki on that copy, and write your own golden set in the scratch folder.
- Never put the real set in the repository (`references/data-policy.md`).
- Only the numbers go into the log below: shares, characters, calls. Never a question or an answer.

### The answer file

```json
{ "<question>": { "answer": "<text>", "cited": ["S1"], "read": ["Notes/Wiki/<name>/<note>.md"],
                  "nothing": false, "calls": 3, "tokens": 0, "extra_chars": 0, "judge_ok": true } }
```

Only `answer` is required. A path of `read` is relative to the arm's root, and `#heading` or ` › section` after it is ignored. A file read twice counts once. A file's cost is cut at 20 000 characters, as `ctx search --get` cuts it. A path outside the root is listed as unknown and costs nothing.

### The briefs

Both arms answer the same way:
- One answer per question, in the language of the question.
- Every value with its source and day.
- A disagreement between sources is given as both values with their sources, never one of them picked.
- When nothing answers the question, the answer is «У базі нічого прямо про це» with `"nothing": true`, and no number is guessed.

- **base:** follow `references/search-protocol.md`. Use `python3 scripts/ctx.py search --q <question> --home <home> --context <context> --json`, then `ctx search --get <id or path>` for the notes you take. Read nothing outside what `ctx` returns.
- **raw:** use Glob, Grep and Read over the raw folder only. Read whatever you need; nothing is distilled for you.

## What it measures

| Field | What |
|---|---|
| `correct` | the share of the rows with an answer where every point is said, no `must_not` is, and the agent did not give up |
| `correct_cited` | the same, and the answer also cites a source of the row |
| `judged` | `correct`, with the judge's `judge_ok` where it gave one, over every row answered (the empty ones too) |
| `points` | the share of all `must` points said |
| `empty_clean` | the share of the empty rows answered «нічого» |
| `wrong`, `gave_up` | the rows that said a `must_not`; the rows with an answer in the set that the agent answered «нічого» |
| `chars_median`, `chars_total` | the characters each answer cost (files read plus `extra_chars`) |
| `calls_median`, `tokens_median` | what the runner recorded, with how many rows had it |
| `by_class` | `[right, rows]` per class — the disagreement and the replaced value are the classes where a base should beat raw text |

**What it does not measure:**
- Characters stand in for tokens. They are counted the same way for both arms, so the ratio holds even where the absolute number does not.
- A 9-question fixture shows that the harness works, not how good a real wiki is.
- The cost of building the wiki is not counted. It is paid once, and the answers it saves are counted here.

## Results log

| Date | Corpus | Host · model | Arm | correct | judged | empty_clean | chars (median) | calls (median) | Note |
|---|---|---|---|---|---|---|---|---|---|
| _not run yet_ | | | | | | | | | the harness and its test are in v4.18.0; the first run is the acceptance of the release |
