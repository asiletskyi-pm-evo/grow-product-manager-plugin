#!/usr/bin/env python3
"""TC-bank-4300 — scripts/hypothesis_bank.py, the hypothesis bank (v4.30.0, references/hypothesis-bank-protocol.md).

Fictional «Zorg» bank (testing/fixtures/hypothesis-bank/) in a temp folder:
- intake: a row with a title, a source and a «because» is `new` and gets an id; no title, no source or no «because» →
  `refused`; the same row twice in a batch → `twice`; a title already in the bank → `exists` and only the new source
  is added; a similar title → `ask`, answered with an id (`exists`) or «new»; any other answer → `bad_answer`; an ICE
  outside its scale is dropped and named; a dry run writes nothing; `--legacy` takes an old list — no «because», its
  own statuses, a decision that does not hold named `bad_decision`;
- decisions: `taken`, `rejected` with a reason class, `deferred` with a day to come back, back `to_decide`; no owner,
  no reason, a day in the past, a duplicate of nothing, a derived status typed by hand, an unknown id — each named and
  not applied; work under way named `open_tasks`; history kept;
- links: epic, tasks, pages, flag, a research with its state; a key or a link that is not one, an unknown field named;
- sync: all tasks to do → `planned`, some done → `in_progress`, all done → `shipped`; a decision of the team is never
  overwritten (`status_conflict`); a task not read → no change; dropped tasks do not count; a hypothesis that had no
  decision → `decided_by_task`; a shipped test with no result → `no_result`;
- a place: a database's CSV read as rows (either language's column names, an unknown column named); status changes
  made there become decisions under the same rules, a derived status typed there is `derived_edited`, a row the bank
  does not know `new_in_place`, the bank's rows missing there counted, a text edit comes back; `rows` gives the place
  what to add and which cells to change, never a delete;
- the queue by ICE across scales, the stale signals, the summary with the task keys, the page with a contact hidden;
- the place's record (`place-set`), and what a review of the script found: a title never emptied, hidden text not
  taken as an edit, one source merged once, a task the tracker no longer has, a reopened hypothesis waiting anew;
- input: read text from files only; a bank, rows or a state that does not read → exit 2; the version before a write
  kept as `.prev`;
- schema: check 39's check_protocol is clean on the tree and names a drift.
Stdlib only; run from the repo root:

  env -u GROW_PM_CONTEXT_PATH -u GROW_PM_PROVIDER_PATHS python3 testing/hypothesis_bank_test.py
"""
import json, os, shutil, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, "scripts", "hypothesis_bank.py")
FIX = os.path.join(ROOT, "testing", "fixtures", "hypothesis-bank")
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import hypothesis_bank as hb  # noqa: E402

fails = 0
TMP = tempfile.mkdtemp(prefix="hypothesis-bank-")
BANK = os.path.join(TMP, "zorg-app.json")
N = [0]


def check(name, cond, detail=""):
    global fails
    fails += not cond
    print(("✅" if cond else "❌"), name, ("" if cond else "-> " + str(detail)[:900]))


def write(obj, name=None):
    N[0] += 1
    path = os.path.join(TMP, name or "in-%d.json" % N[0])
    with open(path, "w", encoding="utf-8") as f:
        if isinstance(obj, str):
            f.write(obj)
        else:
            json.dump(obj, f, ensure_ascii=False)
    return path


def run(*args):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GROW_PM_")}
    env["HOME"] = TMP
    p = subprocess.run([sys.executable, SCRIPT] + list(args), capture_output=True, text=True, env=env)
    res = {}
    for line in p.stdout.splitlines():
        if line.startswith("BANK_RESULT "):
            res = json.loads(line[len("BANK_RESULT "):])
    return p.returncode, res, p


def bank():
    with open(BANK, encoding="utf-8") as f:
        return {h["id"]: h for h in json.load(f)["hypotheses"]}


def fx(name):
    return os.path.join(FIX, name)


def names(res, key="finding"):
    return sorted({f[key] for f in res.get("findings", [])})


T = ["--today", "2026-12-30"]

# ------------------------------------------------------------------ intake
rc, r, _ = run("add", "--bank", BANK, "--rows", fx("rows.json"), "--product", "zorg-app", *T)
v = [x["verdict"] for x in r.get("rows", [])]
check("add: three new, a row with no «because» and one with no title refused, the repeat taken once",
      rc == 0 and v == ["new", "new", "new", "refused", "twice", "refused"], v)
check("add: a dry run creates the ids and writes nothing",
      r.get("create") == ["H-001", "H-002", "H-003"] and r.get("written") is False and not os.path.exists(BANK), r)
check("add: the refusals are named", names(r) == ["no_because", "no_title"], names(r))
check("add: something to tell is `found`", r.get("result") == "found", r.get("result"))

rc, r, _ = run("add", "--bank", BANK, "--rows", fx("rows.json"), "--product", "zorg-app", "--write", *T)
b = bank()
check("add --write: the bank holds the three, waiting for a decision",
      rc == 0 and r.get("written") and sorted(b) == ["H-001", "H-002", "H-003"]
      and all(h["status"] == "to_decide" for h in b.values()), sorted(b))
check("add: the source of the file is the row's, the statement kept in three parts",
      b["H-001"]["sources"] == ["Zorg checkout research, 2026-11"] and b["H-001"]["because"].startswith("7 of 12")
      and b["H-001"]["incomplete"] == [], b["H-001"])
check("add: an ICE keeps its scale, a missing scale is read from the value",
      (b["H-002"]["ice"], b["H-002"]["ice_scale"]) == (8.2, 10) and (b["H-003"]["ice"], b["H-003"]["ice_scale"]) == (210, 1000),
      (b["H-002"]["ice"], b["H-003"]["ice_scale"]))

rc, r, _ = run("add", "--bank", BANK, "--rows", fx("rows-second.json"), *T)
rows = {x["row"]: x for x in r.get("rows", [])}
check("add: the same title in another case is `exists`, a longer one that holds it is `ask`",
      rc == 0 and rows["r1"]["verdict"] == "exists" and rows["r1"]["matches"][0]["id"] == "H-001"
      and rows["r2"]["verdict"] == "ask" and rows["r2"]["matches"][0]["id"] == "H-001" and r.get("result") == "ask", r)
check("add: an existing hypothesis gains only the new source", r.get("merge") == [
    {"id": "H-001", "source": "Zorg support tickets, 2026-12"}], r.get("merge"))
check("add: an ICE above its scale and a task key that is not one are named",
      names(r) == ["bad_ice", "bad_key"], names(r))

rc, r, _ = run("add", "--bank", BANK, "--rows", fx("rows-second.json"), "--answers", write({"r2": "H-999"}), *T)
check("add: an answer naming a hypothesis that was not offered is `bad_answer`, the question stays",
      {x["row"]: x["verdict"] for x in r["rows"]}["r2"] == "ask" and "bad_answer" in names(r), r)
rc, r, _ = run("add", "--bank", BANK, "--rows", fx("rows-second.json"), "--answers", write({"r2": "new", "r9": "new"}), *T)
check("add: «new» makes it new; an answer to a row that was not asked is `bad_answer`",
      {x["row"]: x["verdict"] for x in r["rows"]}["r2"] == "new" and "bad_answer" in names(r), r)
rc, r, _ = run("add", "--bank", BANK, "--rows", fx("rows-second.json"), "--answers", write({"r2": "H-001"}), "--write", *T)
b = bank()
check("add: answered with its id it is `exists`, both sources land on H-001, the new one is H-004",
      rc == 0 and r.get("create") == ["H-004"] and len(b["H-001"]["sources"]) == 3 and b["H-004"]["ice"] is None
      and b["H-004"]["tasks"] == ["PROJ-1301"], (r.get("create"), b["H-001"]["sources"]))
check("add: the version before the write is kept beside the bank", os.path.exists(BANK + ".prev"))
rc, r, _ = run("add", "--bank", BANK, "--rows", fx("rows-second.json"), "--answers", write({"r2": "H-001"}), "--write", *T)
check("add: the same batch again creates and merges nothing",
      r.get("create") == [] and r.get("merge") == [] and r.get("written") is False, r)

rc, r, _ = run("add", "--bank", BANK, "--rows", fx("legacy.json"), *T)
check("add: an old list without «because» is refused without --legacy",
      all(x["verdict"] == "refused" for x in r["rows"]), [x["verdict"] for x in r["rows"]])
rc, r, _ = run("add", "--bank", BANK, "--rows", fx("legacy.json"), "--legacy", "--write", *T)
b = bank()
check("add --legacy: the list's own statuses are taken — shipped, rejected with its class, deferred with its day",
      rc == 0 and b["H-005"]["status"] == "shipped" and b["H-006"]["status"] == "rejected"
      and b["H-006"]["reason_class"] == "test" and b["H-006"]["decided"] == "2026-09-01"
      and b["H-007"]["status"] == "deferred" and b["H-007"]["revisit"] == "2027-03-01",
      {k: b[k]["status"] for k in b})
check("add --legacy: a rejection with no reason is `bad_decision` and waits for a decision",
      b["H-008"]["status"] == "to_decide" and "bad_decision" in names(r), names(r))
check("add --legacy: what the statement lacks is kept as `incomplete`",
      b["H-009"]["incomplete"] == ["if", "then", "because"], b["H-009"]["incomplete"])

# ------------------------------------------------------------------ a place (before any decision in the bank)
rc, pr, _ = run("place-rows", "--bank", BANK, "--csv", fx("place.csv"), "--out", os.path.join(TMP, "place.json"))
check("place-rows: the entries of a database's CSV read as rows, an unknown column named",
      rc == 0 and pr.get("count") == 6 and pr.get("unmapped") == ["Owner note"], pr)
rc, r, _ = run("take", "--bank", BANK, "--place", os.path.join(TMP, "place.json"), *T)
check("take: a status changed in the place is a decision — taken, rejected with its class",
      rc == 0 and r.get("decisions") == [{"id": "H-001", "from": "to_decide", "to": "taken"},
                                         {"id": "H-002", "from": "to_decide", "to": "rejected"}], r.get("decisions"))
check("take: a deferral with no day to come back is a question, not a decision",
      r.get("ask") == ["H-003"] and r.get("result") == "ask", r.get("ask"))
check("take: a derived status typed in the place, rows the bank does not know and its rows missing there are named",
      {"derived_edited", "new_in_place", "missing_in_place", "no_revisit", "no_result"} <= set(names(r)), names(r))
check("take: a text edited in the place comes back as an edit",
      [(e["id"], e["field"]) for e in r.get("edits", [])] == [("H-001", "missing")], r.get("edits"))
check("take: a dry run leaves the bank as it was", bank()["H-001"]["status"] == "to_decide")
rc, pr, _ = run("place-rows", "--bank", BANK, "--csv", fx("place-uk.csv"), "--out", os.path.join(TMP, "place-uk.json"))
rc, r, _ = run("take", "--bank", BANK, "--place", os.path.join(TMP, "place-uk.json"), "--write", *T)
b = bank()
check("take --write: the other language's column names and labels read the same; the three decisions are applied",
      rc == 0 and pr.get("unmapped") == [] and (b["H-001"]["status"], b["H-002"]["status"], b["H-003"]["status"]) ==
      ("taken", "rejected", "deferred") and b["H-002"]["reason_class"] == "test"
      and b["H-003"]["revisit"] == "2027-02-01" and b["H-001"]["decided_by"] == "Pat Moss", r)

# ------------------------------------------------------------------ decisions
dec = [{"id": "H-008", "to": "rejected", "reason": "sellers do not offer it", "by": "Pat Moss"},
       {"id": "H-009", "to": "deferred", "reason": "after the catalogue redesign", "revisit": "2026-01-01", "by": "Pat Moss"},
       {"id": "H-004", "to": "taken"},
       {"id": "H-005", "to": "planned", "by": "Pat Moss"},
       {"id": "H-404", "to": "taken", "by": "Pat Moss"},
       {"id": "H-001", "to": "taken", "by": "Pat Moss"}]
rc, r, _ = run("decide", "--bank", BANK, "--decisions", write(dec), *T)
check("decide: no reason class, a day in the past, no owner, a derived status, an unknown id, no change — none applied",
      rc == 0 and r.get("apply") == [] and r.get("result") == "nothing" and
      names(r) == ["bad_status", "no_change", "no_owner", "no_reason", "no_revisit", "unknown_id"], names(r))
dec = [{"id": "H-008", "to": "rejected", "reason": "the same as the loyalty programme", "reason_class": "duplicate",
        "duplicate_of": "H-008", "by": "Pat Moss"},
       {"id": "H-009", "to": "deferred", "reason": "after the catalogue redesign", "revisit": "2027-04-01",
        "by": "Pat Moss", "date": "2026-12-29"},
       {"id": "H-009", "to": "taken", "by": "Pat Moss"},
       {"id": "H-004", "to": "taken", "by": "Dev Lane", "note": "a feature in the Q&A epic"}]
rc, r, _ = run("decide", "--bank", BANK, "--decisions", write(dec), "--write", *T)
b = bank()
check("decide: a duplicate of itself is refused, the second decision on one id is `twice`, the rest is applied",
      rc == 0 and r.get("result") == "partial" and [x["id"] for x in r.get("apply", [])] == ["H-009", "H-004"]
      and {"bad_duplicate", "twice"} <= set(names(r)) and b["H-008"]["status"] == "to_decide", r)
check("decide: who, when and why are kept, and the history has the move",
      b["H-009"]["decided"] == "2026-12-29" and b["H-009"]["revisit"] == "2027-04-01"
      and b["H-004"]["decided_by"] == "Dev Lane" and b["H-004"]["reason"] == "a feature in the Q&A epic"
      and b["H-004"]["history"][-1]["to"] == "taken", b["H-004"]["history"])
rc, r, _ = run("decide", "--bank", BANK, "--decisions", write([{"id": "H-002", "to": "to_decide", "by": "Pat Moss"}]), *T)
check("decide: a rejected hypothesis is reopened only with what changed", "no_reason" in names(r) and not r["apply"], r)
rc, r, _ = run("decide", "--bank", BANK, "--decisions", write(
    [{"id": "H-008", "to": "rejected", "reason": "the same as the loyalty programme", "reason_class": "duplicate",
      "duplicate_of": "H-007", "by": "Pat Moss"}]), "--write", *T)
check("decide: a duplicate names the hypothesis it repeats",
      bank()["H-008"]["duplicate_of"] == "H-007" and r.get("result") == "clear", r)

# ------------------------------------------------------------------ links
links = [{"id": "H-001", "epic": "PROJ-1300", "tasks": ["PROJ-1302", "PROJ-1303", "bad key"],
          "page": "https://example.com/wiki/pages/1", "feature_page": "http://example.com/plain", "colour": "red",
          "research": {"ref": "https://example.com/wiki/pages/2", "kind": "users", "started": "2026-11-01"}},
         {"id": "H-003", "tasks": ["PROJ-1306"]},
         {"id": "H-007", "tasks": ["PROJ-1305"]},
         {"id": "H-009", "tasks": ["PROJ-1399"]},
         {"id": "H-004", "flag": "ZORG_AUTO_ANSWER_AB", "experiment": "exp-auto-answer-20261201",
          "research": {"ref": "note", "kind": "poll"}},
         {"id": "H-404", "epic": "PROJ-1"}]
rc, r, _ = run("link", "--bank", BANK, "--links", write(links), "--write", *T)
b = bank()
check("link: epic, tasks, the page and a running research are kept",
      rc == 0 and b["H-001"]["epic"] == "PROJ-1300" and b["H-001"]["tasks"] == ["PROJ-1302", "PROJ-1303"]
      and b["H-001"]["page"].endswith("/1") and b["H-001"]["research"][0]["state"] == "running", b["H-001"])
check("link: a key and a link that are not ones, an unknown field, a research of no kind, an unknown id are named",
      names(r) == ["bad_key", "bad_link", "bad_research", "unknown_field", "unknown_id"] and b["H-001"]["feature_page"] == "",
      names(r))
rc, r, _ = run("link", "--bank", BANK, "--links", write(
    [{"id": "H-001", "research": {"ref": "https://example.com/wiki/pages/2", "state": "done",
                                  "finding": "sellers update delivery terms weekly"}}]), "--write", *T)
res = bank()["H-001"]["research"]
check("link: a research is closed with its finding, not added twice",
      len(res) == 1 and res[0]["state"] == "done" and res[0]["kind"] == "users" and res[0]["started"] == "2026-11-01"
      and res[0]["ended"] == "2026-12-30", res)

# ------------------------------------------------------------------ sync
rc, r, _ = run("sync", "--bank", BANK, "--state", fx("state.json"), *T)
ch = {c["id"]: c["to"] for c in r.get("changes", [])}
check("sync: one task done and one to do is `in_progress`; a taken hypothesis follows its task",
      rc == 0 and ch == {"H-001": "in_progress", "H-004": "in_progress"}, ch)
by = {}
for f in r.get("findings", []):
    by.setdefault(f["finding"], []).append(f["id"])
check("sync: the team's deferral is not overwritten by a task in progress — a conflict to look at",
      by.get("status_conflict") == ["H-003"] and bank()["H-003"]["status"] == "deferred", by)
check("sync: a task that was not read changes nothing; tasks that were all dropped do not count",
      by.get("task_unread") == ["H-009"] and by.get("tasks_dropped") == ["H-007"], by)
check("sync: a dry run writes nothing", bank()["H-001"]["status"] == "taken")
rc, r, _ = run("sync", "--bank", BANK, "--state", fx("state.json"), "--write", *T)
b = bank()
check("sync --write: the derived statuses land with their history, by `sync`",
      b["H-001"]["status"] == "in_progress" and b["H-001"]["history"][-1]["by"] == "sync"
      and b["H-005"]["status"] == "shipped", b["H-001"]["history"][-1])
done = {"tasks": [{"key": k, "status_category": "done"} for k in
                  ("PROJ-1201", "PROJ-1301", "PROJ-1302", "PROJ-1303", "PROJ-1305", "PROJ-1306", "PROJ-1399")]}
rc, r, _ = run("sync", "--bank", BANK, "--state", write(done), "--write", *T)
b = bank()
check("sync: every task done is `shipped`; a flag with no test result is `no_result`",
      b["H-001"]["status"] == "shipped" and b["H-004"]["status"] == "shipped"
      and [f["id"] for f in r["findings"] if f["finding"] == "no_result"] == ["H-004"], r.get("findings"))
rc, r, _ = run("link", "--bank", BANK, "--links", write([{"id": "H-008", "tasks": ["PROJ-1304"]}]), "--write", *T)
rc, r, _ = run("sync", "--bank", BANK, "--state", fx("state.json"), *T)
check("sync: a task under a rejected hypothesis that is only to do is no conflict; the read count is told",
      "H-008" not in [f["id"] for f in r["findings"]] and r.get("read") == 7, r.get("findings"))
rc, r, _ = run("decide", "--bank", BANK, "--decisions", write(
    [{"id": "H-008", "to": "to_decide", "reason": "the sellers now ask for it", "by": "Pat Moss"}]), "--write", *T)
done["tasks"].append({"key": "PROJ-1304", "status_category": "To Do"})
rc, r, _ = run("sync", "--bank", BANK, "--state", write(done), "--write", *T)
check("sync: a task under a hypothesis with no decision plans it and says so (`decided_by_task`)",
      bank()["H-008"]["status"] == "planned" and "decided_by_task" in names(r), names(r))
rc, r, _ = run("decide", "--bank", BANK, "--decisions", write(
    [{"id": "H-008", "to": "deferred", "reason": "no capacity", "revisit": "2027-06-01", "by": "Pat Moss"}]), *T)
check("decide: stopping planned work names its open tasks and still applies",
      [f.get("detail") for f in r["findings"] if f["finding"] == "open_tasks"] == ["PROJ-1304"] and r["apply"], r)
rc, r, p = run("sync", "--bank", BANK, "--state", write({"tasks": [{"key": "PROJ-1", "status_category": "odd"}]}))
check("sync: a state with a status category it does not know exits 2", rc == 2 and "does not read" in p.stderr, p.stderr)

# ------------------------------------------------------------------ rows for the place
out = os.path.join(TMP, "rows.json")
rc, r, _ = run("rows", "--bank", BANK, "--lang", "uk", "--out", out, "--current", os.path.join(TMP, "place-uk.json"))
with open(out, encoding="utf-8") as f:
    doc = json.load(f)
check("rows: the place gets the rows it lacks and the cells that changed, with the labels of the language",
      rc == 0 and r.get("ops") == {"add": 6, "edit": 1, "foreign": 0} and doc["header"][2] == "Статус"
      and {e["id"]: e["cells"] for e in doc["ops"]["edit"]}["H-001"]["Статус"] == "Реалізовано", r.get("ops"))
check("rows: an unchanged row is not touched", "H-002" not in [e["id"] for e in doc["ops"]["edit"]], doc["ops"]["edit"])
rc, r, _ = run("rows", "--bank", BANK, "--out", out, "--current", os.path.join(TMP, "place.json"))
check("rows: a row of the place the bank does not know is `foreign_row`, never deleted",
      r.get("ops", {}).get("foreign") == 2 and names(r) == ["foreign_row"], r)
md = os.path.join(TMP, "rows.md")
rc, r, _ = run("rows", "--bank", BANK, "--format", "md", "--status", "rejected,deferred", "--out", md)
with open(md, encoding="utf-8") as f:
    table = f.read().splitlines()
check("rows --format md: a table of the chosen statuses", rc == 0 and r.get("count") == 5 and len(table) == 7
      and table[0].startswith("| No | Hypothesis | Status |") and "Not taken" in table[2], table[:3])
rc, r, p = run("rows", "--bank", BANK, "--status", "frozen", "--out", md)
check("rows: an unknown status exits 2", rc == 2, p.stderr)

# ------------------------------------------------------------------ queue, stale, summary, page
more = [{"title": "Sort the catalogue by discount", "because": "asked in 30 tickets", "ice": 60, "ice_scale": 100,
         "evidence": "write to ana.lyst@example.com for the export"},
        {"title": "A size filter first for clothes", "because": "half of the returns are a wrong size", "ice": 7.8},
        {"title": "A page for a removed product", "because": "these pages get search traffic"}]
rc, r, _ = run("add", "--bank", BANK, "--rows", write({"source": "Zorg catalogue review, 2026-12", "rows": more}),
               "--write", *T)
rc, r, _ = run("queue", "--bank", BANK, "--n", "2")
check("queue: waiting with no task, the highest ICE first across scales, the rest counted",
      rc == 0 and [x["id"] for x in r["items"]] == ["H-011", "H-010"] and r["waiting"] == 3 and r["mixed_scales"]
      and r["no_ice"] == 1, r)
rc, r, _ = run("stale", "--bank", BANK, "--today", "2027-04-15")
sig = {(x["signal"], x["id"]) for x in r.get("items", [])}
check("stale: a deferral whose day has come, a shipped test with no result, a hypothesis undecided for months",
      rc == 0 and {("revisit_due", "H-003"), ("revisit_due", "H-007"), ("revisit_due", "H-009"),
                   ("no_result", "H-004"), ("undecided", "H-010"), ("undecided", "H-011")} <= sig
      and ("undecided", "H-012") not in sig, sorted(sig))
rc, r, _ = run("link", "--bank", BANK, "--links", write(
    [{"id": "H-010", "research": {"ref": "https://example.com/wiki/pages/3", "kind": "data", "started": "2026-12-01"}}]),
               "--write", *T)
rc, r, _ = run("decide", "--bank", BANK, "--decisions", write([{"id": "H-012", "to": "taken", "by": "Pat Moss"}]),
               "--write", *T)
rc, r, _ = run("stale", "--bank", BANK, "--today", "2027-01-20")
sig = {(x["signal"], x["id"]) for x in r.get("items", [])}
check("stale: taken with no task for weeks, a research that runs on",
      {("taken_no_task", "H-012"), ("research_long", "H-010")} <= sig, sorted(sig))
rc, r, _ = run("summary", "--bank", BANK, "--since", "2026-12-30")
check("summary: counts by status, the task keys a sync reads, the changes since a day",
      rc == 0 and r["total"] == 12 and sum(r["counts"].values()) == 12 and r["counts"]["shipped"] == 3
      and "PROJ-1304" in r["task_keys"] and r["research_running"] == 1 and len(r["changes"]) >= 12, r.get("counts"))
page = os.path.join(TMP, "page.md")
rc, r, _ = run("page", "--bank", BANK, "--id", "H-001", "--out", page)
with open(page, encoding="utf-8") as f:
    body = f.read()
check("page: the statement in three parts, the sources, the decision, what came next",
      rc == 0 and r["title"] == "H-001 - Show the delivery date on the product card"
      and "**If** we show the delivery date" in body and "**because** 7 of 12" in body
      and "Zorg support tickets, 2026-12" in body and "PROJ-1302, PROJ-1303" in body and "## Decision" in body, body)
rc, r, _ = run("page", "--bank", BANK, "--id", "H-010", "--lang", "uk", "--out", page)
with open(page, encoding="utf-8") as f:
    body = f.read()
check("page: a person's contact in read text never reaches the page; the other language's words",
      "example.com for" not in body and "[contact hidden]" in body and "## Рішення" in body and "На рішення" in body, body)
rc, r, p = run("page", "--bank", BANK, "--id", "H-404", "--out", page)
check("page: an id the bank does not have exits 2", rc == 2, p.stderr)

# ------------------------------------------------------------------ the place's record
PLACE = {"kind": "confluence-database", "ref": "https://example.com/wiki/spaces/SPACE/database/501",
         "pages_folder": "https://example.com/wiki/spaces/SPACE/folder/502", "columns": {"Owner note": "missing"}}
rc, r, _ = run("place-set", "--bank", BANK, "--place", write(PLACE))
check("place-set: a dry run shows the place and writes nothing",
      rc == 0 and r.get("result") == "clear" and r.get("written") is False and r["place"]["kind"] == "confluence-database", r)
rc, r, _ = run("place-set", "--bank", BANK, "--place", write(PLACE), "--write")
rc2, sm, _ = run("summary", "--bank", BANK)
check("place-set --write: the summary carries the place — its kind, its link, the folder of the pages, the team's column",
      rc == 0 and r.get("written") is True and sm.get("place") == PLACE, sm.get("place"))
rc, pr, _ = run("place-rows", "--bank", BANK, "--csv", fx("place.csv"), "--out", os.path.join(TMP, "place-own.json"))
check("place-rows: a column the team named in the place is read as its field", rc == 0 and pr.get("unmapped") == [], pr)
rc, r, _ = run("place-set", "--bank", BANK, "--place", write(PLACE), "--write")
check("place-set: the same place again changes nothing", rc == 0 and r.get("result") == "nothing" and not r.get("written"), r)
rc, r, _ = run("place-set", "--bank", BANK, "--place",
               write({"kind": "confluence-page", "ref": "wiki/page", "columns": {"Note": "nonsense"}}))
check("place-set: a link that is not a link and a column of an unknown field are named",
      rc == 0 and r.get("result") == "partial" and names(r) == ["bad_link", "unknown_field"] and "ref" not in r["place"], r)
rc, r, p_ = run("place-set", "--bank", BANK, "--place", write({"kind": "somewhere"}))
check("place-set: a kind the protocol does not name exits 2", rc == 2, p_.stderr[-300:])

# ------------------------------------------------------------------ what a review of the script found
rc, r, _ = run("take", "--bank", BANK, "--place", write(
    [{"id": "H-010", "status": "To decide", "title": "", "evidence": "write to [contact hidden] for the export, and the logs"},
     {"id": "H-011", "status": "To decide", "title": "A size filter first, for clothes and shoes"}]), *T)
check("take: a title is never emptied; a cell edited where the place shows hidden text is named, not taken",
      rc == 0 and [(e["id"], e["field"]) for e in r.get("edits", [])] == [("H-011", "title")]
      and [(f["id"], f["detail"]) for f in r["findings"] if f["finding"] == "hidden_text"] == [("H-010", "evidence")], r)
rc, r, _ = run("add", "--bank", BANK, "--rows", write({"source": "Zorg support review, 2027-01", "rows": [
    {"row": "a", "title": "Sort the catalogue by discount", "because": "asked again"},
    {"row": "b", "title": "Sort the catalogue by discount size", "because": "asked again"}]}),
               "--answers", write({"b": "H-010"}), *T)
check("add: two rows that are the same hypothesis give it the new source once",
      rc == 0 and r.get("merge") == [{"id": "H-010", "source": "Zorg support review, 2027-01"}], r.get("merge"))
rc, r, _ = run("sync", "--bank", BANK, "--state", write({"tasks": [
    {"key": "PROJ-1302", "status_category": "In Progress"}, {"key": "PROJ-1303", "gone": True}]}), *T)
check("sync: a task the tracker no longer has does not count",
      rc == 0 and [c for c in r.get("changes", []) if c["id"] == "H-001"] ==
      [{"id": "H-001", "from": "shipped", "to": "in_progress", "why": "0 of 1 tasks done"}], r.get("changes"))
rc, r, p_ = run("queue", "--bank", BANK, "--area-file", os.path.join(TMP, "no-such-area.txt"))
check("queue: an area file that does not read exits 2", rc == 2, p_.stderr[-300:])
run("decide", "--bank", BANK, "--decisions", write([{"id": "H-011", "to": "deferred", "by": "Pat Moss",
    "reason": "after the size table", "revisit": "2027-03-01", "decision_ref": "see the notes"}]), "--write", *T)
run("decide", "--bank", BANK, "--decisions", write([{"id": "H-011", "to": "to_decide", "by": "Pat Moss",
    "reason": "the size table shipped"}]), "--write", "--today", "2027-04-01")
rc, r, _ = run("stale", "--bank", BANK, "--today", "2027-04-15")
sig = {(x["signal"], x["id"]) for x in r.get("items", [])}
check("stale: a reopened hypothesis waits anew — `undecided` counts from its last move; a record link that is no link is not kept",
      rc == 0 and ("undecided", "H-011") not in sig and bank()["H-011"]["decision_ref"] == "", sorted(sig))
rc, r, _ = run("page", "--bank", BANK, "--id", "H-010", "--lang", "uk", "--out", page)
with open(page, encoding="utf-8") as f:
    body = f.read()
check("page: a research's state is shown by its word", "— триває" in body, body)

# ------------------------------------------------------------------ input
rc, r, p = run("add", "--bank", os.path.join(TMP, "none.json"), "--rows", fx("rows.json"))
check("a bank that is not there and no --product exits 2", rc == 2 and "does not read" in p.stderr, p.stderr)
rc, r, p = run("queue", "--bank", write("{not json"))
check("a bank that is not JSON exits 2", rc == 2, p.stderr)
rc, r, p = run("queue", "--bank", write({"schema": "other/1"}))
check("a file of another schema exits 2", rc == 2, p.stderr)
rc, r, p = run("add", "--bank", BANK, "--rows", write({"rows": "text"}))
check("rows that are not a list exit 2", rc == 2, p.stderr)
rc, r, p = run("add", "--bank", os.path.join(TMP, "x.json"), "--rows", fx("rows.json"), "--product", "zorg", "--prefix", "H1")
check("a prefix that is not letters exits 2", rc == 2, p.stderr)
rc, r, p = run("decide", "--bank", BANK)
check("a missing argument exits 2", rc == 2, p.stderr[-200:])
rc, r, _ = run("add", "--bank", os.path.join(TMP, "g.json"), "--rows", fx("rows.json"), "--product", "zorg-app",
               "--prefix", "Г", "--write", *T)
check("the prefix of the ids is the team's own letter", r.get("create") == ["Г-001", "Г-002", "Г-003"], r.get("create"))
ro = os.path.join(TMP, "ro")
os.makedirs(ro)
shutil.copy(BANK, os.path.join(ro, "b.json"))
os.chmod(ro, 0o500)
rc, r, p = run("decide", "--bank", os.path.join(ro, "b.json"), "--decisions",
               write([{"id": "H-011", "to": "taken", "by": "Pat Moss"}]), "--write", *T)
check("a bank that cannot be written exits 1" if os.geteuid() else "a bank that cannot be written (root: skipped)",
      rc == 1 if os.geteuid() else True, (rc, p.stderr))
os.chmod(ro, 0o700)

# ------------------------------------------------------------------ schema, check 39
rc, sc, _ = run("schema")
check("schema lists the statuses and the commands",
      rc == 0 and sc.get("statuses") == list(hb.STATUSES) and sc.get("commands") == list(hb.COMMANDS))
check("the place's words cover every status and reason class in both languages",
      all(set(hb.STATUS_LABEL[l]) == set(hb.STATUSES) and set(hb.REASON_LABEL[l]) == set(hb.REASONS)
          for l in hb.STATUS_LABEL) and set(hb.HUMAN) | set(hb.DERIVED) | {"to_decide"} == set(hb.STATUSES))
errs = hb.check_protocol(ROOT)
check("check_protocol: clean on the tree", errs == [], errs)
orig = hb.REASONS
hb.REASONS = orig + ("mood",)
check("check_protocol: a reason class the protocol lacks is named", any("REASONS" in e for e in hb.check_protocol(ROOT)))
hb.REASONS = orig
orig = hb.FIELDS
hb.FIELDS = orig + ("colour",)
check("check_protocol: a field the protocol lacks is named", any("FIELDS" in e for e in hb.check_protocol(ROOT)))
hb.FIELDS = orig

shutil.rmtree(TMP, ignore_errors=True)
print("\n%s — %d failed" % ("GREEN ✅" if not fails else "RED ❌", fails))
sys.exit(1 if fails else 0)
