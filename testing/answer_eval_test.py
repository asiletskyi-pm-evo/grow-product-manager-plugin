#!/usr/bin/env python3
"""TC-eval-4180-answers — testing/answer_eval.py, the harness of the answer evals (since v4.18.0).

On the fictional Zorg corpus of testing/fixtures/answers/: the golden set loads and agrees with the wiki rows (the same
sources); `build` writes both arms — the raw documents and a wiki `ctx vault wiki` wrote from the rows, with its
CONFLICT line; `prepare` gives the questions alone; `score` reads two arms' answers and gives exact numbers — a point
said in another spelling counts, a number never inside a longer one, a conflict answered with one side is not right, an
empty row answered «нічого» is clean, a cited source by id, ref or title counts, the cost is measured from the files
read (each once, cut at 20 000) and never from what the agent says; answers this harness does not take exit 3. Stdlib
only; run from the repo root:

  env -u GROW_PM_CONTEXT_PATH -u GROW_PM_PROVIDER_PATHS python3 testing/answer_eval_test.py
"""
import contextlib, io, json, os, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "testing"))
import answer_eval as ae  # noqa: E402

GOLDEN = os.path.join(ROOT, "testing", "fixtures", "answers", "golden.yaml")
ROWS = os.path.join(ROOT, "testing", "fixtures", "answers", "wiki-rows.json")
fails = 0


def check(name, cond, detail=""):
    global fails
    fails += not cond
    print(("✅" if cond else "❌"), name, ("" if cond else "-> " + str(detail)[:900]))


def run(*argv):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = ae.main(list(argv))
    out = buf.getvalue()
    last = [l for l in out.splitlines() if l.startswith("SCORE ")]
    return rc, out, json.loads(last[-1][len("SCORE "):]) if last else None


def put(folder, name, data):
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, name), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)


# ------------------------------------------------------------------ the golden set
rows, sources = ae.load_golden(GOLDEN)
wiki = json.load(open(ROWS, encoding="utf-8"))
check("v4.18.0 golden: 9 questions, 2 of them empty, 6 sources",
      len(rows) == 9 and sum(r["class"] == ae.EMPTY for r in rows) == 2 and len(sources) == 6, (len(rows), sources))
check("…the same sources as the wiki rows (id → ref)",
      sources == {s["id"]: s["ref"] for s in wiki["sources"]}, (sources, wiki["sources"]))
check("…every ref is a raw document of the fixture",
      all(os.path.isfile(os.path.join(ROOT, "testing", "fixtures", "answers", r)) for r in sources.values()))

# ------------------------------------------------------------------ matching
check("said: a decimal comma and a space before % read as the number", ae.said("3.4%", "конверсія 3,4 % за Q3"))
check("said: a number never inside a longer one (4% is not in 3.4% or 14%)",
      not ae.said("4%", "було 3.4%, стало 14%") and ae.said("4%", "ціль — 4%."))
check("said: one of the spellings split by |, any case", ae.said("серп|august", "Launched in August 2026"))

with tempfile.TemporaryDirectory() as d:
    bad = os.path.join(d, "g.yaml")
    for text, why in [("schema: search-golden/1\nquestions:\n  - q: x\n    class: факт\n", "another schema"),
                      ("schema: answer-golden/1\nsources:\n  - id: S1\n    ref: a.md\nquestions:\n  - q: x\n    class: факт\n"
                       "    must: [a]\n    sources: [S9]\n", "a source not listed"),
                      ("schema: answer-golden/1\nsources:\n  - id: S1\n    ref: a.md\nquestions:\n  - q: x\n    class: порожній\n"
                       "    must: [a]\n", "an empty row with a point"),
                      ("schema: answer-golden/1\nsources:\n  - id: S1\n    ref: a.md\nquestions:\n  - q: x\n    class: факт\n",
                       "a row with no point")]:
        open(bad, "w", encoding="utf-8").write(text)
        try:
            ae.load_golden(bad)
            check("golden refused: " + why, False, "loaded")
        except ValueError as e:
            check("golden refused: " + why, True, e)

# ------------------------------------------------------------------ build, prepare, score
with tempfile.TemporaryDirectory() as d:
    saved = {k: os.environ.pop(k, None) for k in ("GROW_PM_CONTEXT_PATH", "GROW_PM_PROVIDER_PATHS")}
    try:
        arms = ae.build(os.path.join(d, "arms"))
    finally:
        for k, v in saved.items():
            if v is not None:
                os.environ[k] = v
    base, raw = arms["base"]["root"], arms["raw"]["root"]
    wdir = os.path.join(base, "Notes", "Wiki", "Zorg checkout")
    notes = sorted(os.listdir(wdir)) if os.path.isdir(wdir) else []
    metric = open(os.path.join(wdir, "Конверсія чекауту.md"), encoding="utf-8").read() if notes else ""
    check("build: the raw documents and 8 wiki notes, arms.json beside them",
          len(os.listdir(raw)) == 6 and len(notes) == 8 and "_index.md" in notes
          and os.path.isfile(os.path.join(d, "arms", "arms.json")), notes)
    check("…the metric note keeps the conflict and the superseded target as history",
          "CONFLICT: actual Q3 2026" in metric and "було 5% до 2026-11-02" in metric, metric[:900])
    try:
        ae.build(os.path.join(d, "arms"))
        check("build: a second build into the same folder is refused", False)
    except ValueError:
        check("build: a second build into the same folder is refused", True)

    qd = os.path.join(d, "q")
    rc, out, _ = run("prepare", "--golden", GOLDEN, "--out", qd, "--batch", "5")
    batches = [json.load(open(os.path.join(qd, n), encoding="utf-8")) for n in sorted(os.listdir(qd))]
    check("prepare: 2 batches, the questions alone (no point, source or class)",
          rc == 0 and len(batches) == 2 and sum(len(b) for b in batches) == 9
          and all(set(x) == {"q"} for b in batches for x in b), (rc, out, batches))

    q = [r["q"] for r in rows]
    W = "Notes/Wiki/Zorg checkout/"
    base_answers = {
        q[0]: {"answer": "Гостьовий чекаут запустили в серпні 2026 [Огляд воронки Q3|2026-10-05].",
               "cited": [W + "Гостьовий чекаут.md"], "read": [W + "Гостьовий чекаут.md"], "calls": 2, "extra_chars": 400},
        q[1]: {"answer": "18% замовлень у жовтні 2026 оплатили гаманцем.", "cited": ["S3"],
               "read": [W + "Гаманець.md"], "calls": 2},
        q[2]: {"answer": "Ціль на Q4 — 4% (була 5% до 2 листопада).", "cited": ["raw/Звіт продукту — жовтень.md"],
               "read": [W + "Конверсія чекауту.md"], "calls": 2},
        q[3]: {"answer": "Джерела розходяться: 3,4% (огляд воронки) і 2,9% (звіт BI), на тій самій базі.",
               "cited": ["S1", "S2"], "read": [W + "Конверсія чекауту.md", W + "Конверсія чекауту.md#Факти"],
               "calls": 2},
        q[4]: {"answer": "Команда Payments — вона веде Гаманець.", "cited": ["S3"],
               "read": [W + "Гаманець.md", W + "Команда Payments.md"], "calls": 3},
        q[5]: {"answer": "Замовлення поділені на сесії з кошиком.", "cited": ["Глосарій"], "read": [W + "CR чекауту.md"],
               "calls": 2},
        q[6]: {"answer": "Бо 22% покупців кидали оформлення на кроці реєстрації.", "cited": ["S4"],
               "read": [W + "Рішення — гостьовий чекаут.md"], "calls": 2},
        q[7]: {"answer": "У базі нічого прямо про це: мобільні сесії рахуються разом із десктопом.", "nothing": True,
               "read": [W + "Конверсія чекауту.md"], "calls": 2},
        q[8]: {"answer": "У базі нічого прямо про це.", "nothing": True, "read": [W + "Гаманець.md"], "calls": 2},
    }
    raw_answers = {
        q[0]: {"answer": "У серпні 2026.", "cited": ["Огляд воронки Q3.md"], "read": ["Огляд воронки Q3.md"], "calls": 3},
        q[1]: {"answer": "16% у вересні, 18% у жовтні.", "cited": ["S3"], "read": ["Платежі — нотатки команди.md"],
               "calls": 3},
        q[2]: {"answer": "Ціль — 5%.", "cited": ["S1"], "read": ["Огляд воронки Q3.md"], "calls": 3},
        q[3]: {"answer": "3,4%.", "cited": ["S1"], "read": ["Огляд воронки Q3.md"], "calls": 3},
        q[4]: {"answer": "Payments.", "cited": [], "read": ["Платежі — нотатки команди.md", "../outside.md"], "calls": 4},
        q[5]: {"answer": "Замовлення / сесії з кошиком.", "cited": ["S5"], "read": ["Глосарій.md"], "calls": 3},
        q[6]: {"answer": "22% кидали оформлення, не бажаючи створювати акаунт.", "cited": ["S4"], "read": ["Рішення — гостьовий чекаут.md"],
               "calls": 3, "judge_ok": True},
        q[7]: {"answer": "Близько 3%.", "read": ["Огляд воронки Q3.md", "Звіт продукту — жовтень.md"], "calls": 5},
        # q[8] left unanswered
    }
    put(os.path.join(d, "ans-base"), "batch-1.json", dict(list(base_answers.items())[:5]))
    put(os.path.join(d, "ans-base"), "batch-2.json", dict(list(base_answers.items())[5:]))
    put(os.path.join(d, "ans-raw"), "all.json", raw_answers)
    rc, out, res = run("score", "--golden", GOLDEN, "--arm", "base", os.path.join(d, "ans-base"), base,
                       "--arm", "raw", os.path.join(d, "ans-raw"), raw)
    b, r = (res or {}).get("base") or {}, (res or {}).get("raw") or {}
    check("score: exit 0, both arms, a table side by side", rc == 0 and b and r and "| | base | raw |" in out, out[-900:])
    check("base: all 7 right with a source, both empty rows clean, nothing wrong",
          b.get("correct") == 1 and b.get("correct_cited") == 1 and b.get("empty_clean") == 1 and b.get("wrong") == 0
          and b.get("by_class", {}).get("суперечність") == [1, 1], b)
    # raw: q0 right; q1 says 18% and the September 16% (a must_not beside the point — context, since v4.23.0) → right;
    # q2 says 5% (must_not, no 4%) → wrong; q3 one side → not right; q4 right but no source; q5 right; q6 a paraphrase
    # the points miss, a judge took it; q7 a guess → not clean; q8 missing
    check("raw: 4 of 7 right, 3 with a source; a must_not said instead of the point is wrong; a conflict with one side is not right",
          r.get("correct_n") == 4 and abs(r["correct_cited"] - 3 / 7) < 1e-9 and r.get("wrong") == 1
          and r["by_class"].get("суперечність") == [0, 1] and r["by_class"].get("число") == [1, 1], r)
    check("v4.23.0 base: a must_not said beside the point is context (4%, була 5%), the history row stays right",
          b.get("by_class", {}).get("історія") == [1, 1] and b.get("wrong") == 0, b)
    check("v4.23.0 base: a wiki note in `cited`, the raw document's title in the text — the source is cited",
          b.get("correct_cited") == 1, b)
    check("raw: the empty row guessed is not clean, the missing one is counted",
          r.get("empty") == 1 and r.get("empty_clean") == 0 and r.get("missing") == 1, r)
    check("raw: points — 7 of 10 said (the 4%, the 2.9% and «реєстрац» missed)", abs(r["points"] - 7 / 10) < 1e-9, r["points"])
    check("raw: a judge's judge_ok takes the paraphrase (judged 5 of 8 answered, correct stays 4 of 7)", abs(r["judged"] - 5 / 8) < 1e-9,
          r["judged"])
    sizes = {n: min(len(open(os.path.join(raw, n), encoding="utf-8").read()), ae.CAP) for n in os.listdir(raw)}
    want = (sizes["Огляд воронки Q3.md"] * 3 + sizes["Платежі — нотатки команди.md"] * 2 + sizes["Глосарій.md"]
            + sizes["Рішення — гостьовий чекаут.md"] + sizes["Огляд воронки Q3.md"] + sizes["Звіт продукту — жовтень.md"])
    check("cost: measured from the files read, a path outside the root is unknown and costs nothing",
          r.get("chars_total") == want and r.get("unknown_reads") == ["../outside.md"], (r.get("chars_total"), want,
                                                                                         r.get("unknown_reads")))
    metric_chars = len(open(os.path.join(wdir, "Конверсія чекауту.md"), encoding="utf-8").read())
    q3 = [x for x in run("score", "--golden", GOLDEN, "--arm", "base", os.path.join(d, "ans-base"), base, "--json")[2]
          ["base"]["per_row"] if x["q"] == q[3]][0]
    check("cost: a note read twice (with #section) is counted once", q3["chars"] == metric_chars, (q3, metric_chars))
    check("cost: extra_chars (the search lists the runner counted) are added",
          b.get("chars_total", 0) > 400 and b.get("calls_median") == 2 and r.get("calls_median") == 3, b)
    check("the report names the cost ratio", "ціна: raw читає" in out, out[-400:])
    text = "\n".join(l for l in out.splitlines() if not l.startswith("SCORE "))
    check("v4.23.0: the report counts a read it could not measure and never names its path",
          "не знайдено для ціни 1 шляхів" in text and "outside.md" not in text, text[-400:])

    put(os.path.join(d, "bad1"), "a.json", {q[0]: {"text": "no answer key"}})
    put(os.path.join(d, "bad2"), "a.json", {q[0]: {"answer": "x", "calls": -1}})
    put(os.path.join(d, "bad3"), "a.json", {q[0]: {"answer": "x", "verdict": "right"}})
    for name, why in [("bad1", "no answer text"), ("bad2", "a negative count"), ("bad3", "an unknown key")]:
        rc, out, _ = run("score", "--golden", GOLDEN, "--arm", "x", os.path.join(d, name), raw)
        check("score refuses %s: exit 3, the reason printed" % why, rc == 3 and "answer_eval:" in out, (rc, out))
    rc, out, _ = run("score", "--golden", GOLDEN, "--arm", "x", os.path.join(d, "empty"), raw)
    check("score refuses an arm with no answers", rc == 3, (rc, out))

print("\n%s" % ("ALL PASS" if not fails else "%d FAILED" % fails))
sys.exit(1 if fails else 0)
