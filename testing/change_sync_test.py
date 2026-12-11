#!/usr/bin/env python3
"""TC-sync-4200 — scripts/change_sync.py, the change sync's planner (v4.20.0, references/change-sync-protocol.md).

Fictional «Zorg» feature PROJ-1234.2 (testing/fixtures/change-sync/) in a temp folder:
- the delta: a changed FR, a changed AC, an FR struck through (removed, its number kept), an added FR; a renumbered
  text is `renumbered`, not a removal and an addition; markup and spacing are not a change; a block change is;
- the tasks by status: not started → edit; in progress → a comment and the edit held; closed → never edited, a
  follow-up task and its link; an item an open task carries gives a closed one no follow-up; an added FR → one new
  task; a task that names no item → `untraced`; a task of another page → `other_page`, never touched;
- the second run: the page as the draft → `in_sync`, nothing; a record with `pending` → only that, and a comment
  replayed without its held edit; a pending task that is gone → `pending_gone`; a page edited by hand since the
  record → `page_edited`; a record of another page is ignored;
- the page: markdown and the HTML a page read returns give the same items; no FR table → `blocked`; an id twice →
  `blocked`, no write;
- record: only the field `change_sync` changes, every other byte stays (LF and CRLF), a second record replaces it;
- input: read text comes from files only; a state that is not JSON, a key that is not a key and a bad pending line
  are refused with exit 2;
- coverage (v4.24.0): every item's state by the tasks that trace it (planned, in progress, done, uncovered, removed),
  the counts, untraced / other-page / unknown-item / removed-open tasks; the PM's answers → one trace_task per open
  task (only its trace line, read back as the same trace), a closed task never edited and its answer kept for the
  note, «none» silences untraced, a bad answer is unused; `trace` keeps the answers in `change_sync.traced` with the
  other fields, a later `record` keeps them, coverage and plan read them, an open task traced only there is planned
  again;
- the tasks read by the Epic (v4.28.0): a task of another feature (its label, no trace to this page) is passed over;
  one with this page's trace and no feature label is the feature's and `unlabelled`; a state without labels as before;
- schema: check 34's check_protocol is clean on the tree and names a drift.
Stdlib only; run from the repo root:

  env -u GROW_PM_CONTEXT_PATH -u GROW_PM_PROVIDER_PATHS python3 testing/change_sync_test.py
"""
import json, os, shutil, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, "scripts", "change_sync.py")
FIX = os.path.join(ROOT, "testing", "fixtures", "change-sync")
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import change_sync  # noqa: E402

fails = 0


def check(name, cond, detail=""):
    global fails
    fails += not cond
    print(("✅" if cond else "❌"), name, ("" if cond else "-> " + str(detail)[:900]))


TMP = tempfile.mkdtemp(prefix="change-sync-")
BEFORE = os.path.join(FIX, "page-before.md")
AFTER = os.path.join(FIX, "page-after.md")
with open(os.path.join(FIX, "state.json"), encoding="utf-8") as f:
    STATE = json.load(f)


def run(*args):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GROW_PM_")}
    env["HOME"] = TMP
    p = subprocess.run([sys.executable, SCRIPT] + list(args), capture_output=True, text=True, env=env)
    res = {}
    for line in p.stdout.splitlines():
        if line.startswith("SYNC_RESULT "):
            res = json.loads(line[len("SYNC_RESULT "):])
    return p.returncode, res, p


n = [0]


def write(text, ext=".md"):
    n[0] += 1
    path = os.path.join(TMP, "f%d%s" % (n[0], ext))
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(text)
    return path


def state(**kw):
    st = json.loads(json.dumps(STATE))
    st.update(kw)
    return write(json.dumps(st, ensure_ascii=False), ".json")


def note_copy(crlf=False):
    with open(os.path.join(FIX, "note.md"), encoding="utf-8") as f:
        text = f.read()
    return write(text.replace("\n", "\r\n") if crlf else text)


def plan(before=BEFORE, after=AFTER, st=None, note=None):
    args = ["plan", "--before", before, "--after", after, "--state", st or state()]
    if note:
        args += ["--note", note]
    return run(*args)


def ops(res, op=None, key=None):
    return [a for a in res.get("actions", []) if (op is None or a["op"] == op) and (key is None or a.get("key") == key
                                                                                       or a.get("follows") == key)]


def kinds(res):
    return {d["id"]: d["kind"] for d in res.get("delta", [])}


def findings(res, name=None):
    return [f for f in res.get("findings", []) if name is None or f["finding"] == name]


# ------------------------------------------------------------------ the delta
rc, r, p = plan()
check("plan: exit 0, state changes", rc == 0 and r.get("state") == "changes", p.stdout + p.stderr)
check("delta: FR-2 and FR-4 changed, FR-3 removed (struck), FR-5 added, AC-2 changed",
      kinds(r) == {"FR-2": "changed", "FR-3": "removed", "FR-4": "changed", "FR-5": "added", "AC-2": "changed"}, kinds(r))
check("delta: FR rows first, then AC", [d["id"] for d in r["delta"]] == ["FR-2", "FR-3", "FR-4", "FR-5", "AC-2"])
check("delta: before and after text carried", r["delta"][0]["before"].startswith("Картка показує")
      and "платіжну систему" in r["delta"][0]["after"])
check("page: one update_page with a history row", len(ops(r, "update_page")) == 1
      and ops(r, "update_page")[0]["history_row"] is True
      and ops(r, "update_page")[0]["reasons"] == ["changed", "added", "removed"])

# ------------------------------------------------------------------ tasks by status
check("not started (PROJ-1301, FR 1, 2): edited for FR-2 only",
      [(a["op"], [i["id"] for i in a["items"]]) for a in ops(r, key="PROJ-1301")] == [("edit_task", ["FR-2"])])
inprog = ops(r, key="PROJ-1302")
check("in progress (PROJ-1302): a comment, and the edit held",
      [(a["op"], bool(a.get("held"))) for a in inprog] == [("comment_task", False), ("edit_task", True)], inprog)
check("in progress: FR-4 and AC-2 (the DoD's AC) both carried", [i["id"] for i in inprog[0]["items"]] == ["FR-4", "AC-2"])
check("a held edit has no pending line (the PM decides in the preview)", "pending" not in inprog[1])
closed = ops(r, key="PROJ-1303")
check("closed (PROJ-1303): never edited — a follow-up task and its link",
      [(a["op"], a["key"]) for a in closed] == [("create_task", "$new"), ("link_follow_up", "$new")], closed)
check("closed + removed FR: removed_shipped", [f["ids"] for f in findings(r, "removed_shipped")] == [["FR-3"]])
new = [a for a in ops(r, "create_task") if a["follows"] is None]
check("added FR-5: one new task", len(new) == 1 and [i["id"] for i in new[0]["items"]] == ["FR-5"])
check("a task naming no item: untraced, no write", [f["key"] for f in findings(r, "untraced")] == ["PROJ-1304"]
      and not ops(r, key="PROJ-1304"))
check("a task of another page: other_page, never touched", [f["key"] for f in findings(r, "other_page")] == ["PROJ-1305"]
      and not ops(r, key="PROJ-1305"))
check("pending lines: one per write that can fail",
      sorted(a["pending"] for a in r["actions"] if "pending" in a) == sorted([
          "PROJ-1301 edit_task FR-2:changed", "PROJ-1302 comment_task FR-4:changed,AC-2:changed",
          "PROJ-1303 create_task FR-3:removed", "- create_task FR-5:added"]))

# an open follow-up carries FR-3: the closed task gets no second follow-up
st = json.loads(json.dumps(STATE))
st["tasks"].append({"key": "PROJ-1306", "summary": "[BE] Прибрати галочку", "status": "To Do", "status_category": "new",
                    "description": "Requirements: https://zorg.example/wiki/spaces/SPACE/pages/900100 — FR 3"})
rc, r2, _ = plan(st=write(json.dumps(st, ensure_ascii=False), ".json"))
check("an item an open task carries: no follow-up of the closed one", not ops(r2, key="PROJ-1303")
      and [a["op"] for a in ops(r2, key="PROJ-1306")] == ["edit_task"] and not findings(r2, "removed_shipped"))
# a concept page linked elsewhere in the task: not the trace's page
st = json.loads(json.dumps(STATE))
st["tasks"][0]["description"] = ("Concept: https://zorg.example/wiki/spaces/SPACE/pages/900050/Concept\n\n"
                                 "## Requirements\n\n[PROJ-1234.2](https://zorg.example/wiki/x/AbCd) — FR 1, 2")
rc, r1b, _ = plan(st=write(json.dumps(st, ensure_ascii=False), ".json"))
check("a concept page linked outside the trace line: still this page's task",
      [a["op"] for a in ops(r1b, key="PROJ-1301")] == ["edit_task"]
      and "PROJ-1301" not in [f["key"] for f in findings(r1b, "other_page")])
# a task that already names the added FR: no new task
st = json.loads(json.dumps(STATE))
st["tasks"][0]["description"] += "\nFR 5"
rc, r3, _ = plan(st=write(json.dumps(st, ensure_ascii=False), ".json"))
check("an added FR a task already names: no new task", not [a for a in ops(r3, "create_task") if a["follows"] is None])

# ------------------------------------------------------------------ the delta's edges
B = """| № | Блок | Вимоги |
|---|---|---|
| 1 | A | Перший пункт |
| 2 | A | Другий пункт |
| 3 | B | Третій пункт |
"""
renum = B.replace("| 2 | A | Другий пункт |\n| 3 | B | Третій пункт |",
                  "| 2 | A | Новий пункт |\n| 3 | A | Другий пункт |\n| 4 | B | Третій пункт |")
rc, r4, _ = plan(before=write(B), after=write(renum), st=state(tasks=[]))
check("a text moved to another number: renumbered, not removed + added",
      [(d["id"], d["kind"], d.get("new_id")) for d in r4["delta"]] ==
      [("FR-2", "renumbered", "FR-3"), ("FR-2", "added", None), ("FR-3", "renumbered", "FR-4")], r4["delta"])
check("renumbered: a finding per moved item", len(findings(r4, "renumbered")) == 2)
markup = B.replace("Перший пункт", "**Перший**   пункт")
rc, r5, _ = plan(before=write(B), after=write(markup), st=state(tasks=[]))
check("markup and spacing are not a change", r5.get("state") == "in_sync" and not r5["actions"], r5)
block = B.replace("| 3 | B |", "| 3 | C |")
rc, r6, _ = plan(before=write(B), after=write(block), st=state(tasks=[]))
check("a block change is a change", kinds(r6) == {"FR-3": "changed"})
check("changes and no tasks: no_tasks", len(findings(r6, "no_tasks")) == 1)

HTML = ("<h2>5.2</h2><table><tbody><tr><th>№</th><th>Блок</th><th>Вимоги</th></tr>"
        "<tr><td>1</td><td>A</td><td><p>Перший пункт</p></td></tr>"
        "<tr><td>2</td><td>A</td><td>Другий пункт</td></tr>"
        "<tr><td>3</td><td>B</td><td><s>Третій пункт</s></td></tr></tbody></table>")
rc, r7, _ = plan(before=write(B), after=write(HTML, ".html"), st=state(tasks=[]))
check("an HTML page reads like markdown; <s> is a struck row", kinds(r7) == {"FR-3": "removed"}, r7)
rc, r8, _ = plan(before=write("# Нотатка\n\nТаблиць немає.\n"), after=write(B), st=state(tasks=[]))
check("no FR table: blocked, nothing planned", r8.get("state") == "blocked" and not r8["actions"]
      and findings(r8, "no_fr_table"))
rc, r9, _ = plan(before=write(B), after=write(B + "| 2 | A | Ще раз |\n"), st=state(tasks=[]))
check("an id twice: blocked, nothing planned", r9.get("state") == "blocked" and findings(r9, "duplicate_id"))

# ------------------------------------------------------------------ the second run and the record
rc, r10, _ = plan(before=AFTER, after=AFTER)
check("the page as the draft: in_sync, nothing", r10.get("state") == "in_sync" and not r10["actions"], r10)
note = note_copy()
with open(note, encoding="utf-8", newline="") as f:
    orig = f.read()
pend = write(json.dumps(["PROJ-1302 comment_task FR-4:changed,AC-2:changed", "- create_task FR-5:added",
                         "PROJ-1999 edit_task FR-1:changed"]), ".json")
rc, rr, p = run("record", "--note", note, "--page-id", "900100", "--version", "8", "--after", AFTER, "--pending", pend)
check("record: exit 0", rc == 0 and rr.get("ok"), p.stdout + p.stderr)
with open(note, encoding="utf-8", newline="") as f:
    rec_text = f.read()
check("record: only the field change_sync added, every other byte kept",
      rec_text.replace(rec_text[rec_text.index("change_sync:"):rec_text.index("---", 4)], "") == orig)
st8 = STATE.copy()
st8 = dict(STATE, page=dict(STATE["page"], version=8))
rc, r11, _ = plan(before=AFTER, after=AFTER, st=write(json.dumps(st8, ensure_ascii=False), ".json"), note=note)
check("pending: state pending, only what was left",
      r11.get("state") == "pending" and sorted((a["op"], a["key"]) for a in r11["actions"]) ==
      [("comment_task", "PROJ-1302"), ("create_task", "$new")], r11.get("actions"))
check("pending: a comment replayed without its held edit", not [a for a in r11["actions"] if a.get("held")])
check("pending: a task that is gone → pending_gone", [f["key"] for f in findings(r11, "pending_gone")] == ["PROJ-1999"])
check("pending: no page update without a delta", not ops(r11, "update_page"))
rc, _, _ = run("record", "--note", note, "--page-id", "900100", "--version", "9", "--after", AFTER)
with open(note, encoding="utf-8", newline="") as f:
    t2 = f.read()
check("a second record replaces the field, pending cleared", t2.count("change_sync:") == 1 and "pending" not in t2
      and "page_version: 9" in t2)
st9 = dict(STATE, page=dict(STATE["page"], version=11))
rc, r12, _ = plan(before=BEFORE, after=AFTER, st=write(json.dumps(st9, ensure_ascii=False), ".json"), note=note)
check("the page edited by hand since the record: page_edited", findings(r12, "page_edited") and
      findings(r12, "page_edited")[0]["since"] == 9)
st_other = dict(STATE, page=dict(STATE["page"], id="900777", version=11))
rc, r13, _ = plan(before=BEFORE, after=AFTER, st=write(json.dumps(st_other, ensure_ascii=False), ".json"), note=note)
check("a record of another page is ignored", not findings(r13, "page_edited"))
crlf = note_copy(crlf=True)
with open(crlf, encoding="utf-8", newline="") as f:
    corig = f.read()
run("record", "--note", crlf, "--page-id", "900100", "--version", "8", "--after", AFTER)
with open(crlf, encoding="utf-8", newline="") as f:
    ctext = f.read()
check("record: a CRLF note keeps CRLF", "change_sync:\r\n" in ctext and ctext.count("\n") == ctext.count("\r\n"))

# ------------------------------------------------------------------ input
bad = write("{not json", ".json")
check("a state that is not JSON: exit 2", plan(st=bad)[0] == 2)
check("a key that is not a key: exit 2",
      plan(st=state(tasks=[{"key": "proj 1; rm", "status_category": "new"}]))[0] == 2)
check("a status category that is not Jira's: exit 2",
      plan(st=state(tasks=[{"key": "PROJ-1", "status_category": "doing"}]))[0] == 2)
check("a bad pending line: exit 2", run("record", "--note", note_copy(), "--page-id", "900100", "--version", "8",
                                        "--after", AFTER, "--pending", write('["PROJ-1 delete_task FR-1:changed"]',
                                                                            ".json"))[0] == 2)
check("record with a bad page id: exit 2",
      run("record", "--note", note_copy(), "--page-id", "x1", "--version", "1", "--after", AFTER)[0] == 2)

# ------------------------------------------------------------------ coverage (v4.24.0)
def cov(page=AFTER, st=None, note=None, answers=None):
    args = ["coverage", "--page", page, "--state", st or state()]
    if note:
        args += ["--note", note]
    if answers is not None:
        args += ["--answers", write(json.dumps(answers, ensure_ascii=False), ".json")]
    return run(*args)


def item_states(res):
    return {r["id"]: r["state"] for r in res.get("items", [])}


rc, c1, p = cov()
check("coverage: exit 0, gaps", rc == 0 and c1.get("state") == "gaps", p.stdout + p.stderr)
check("coverage: item states on the draft page",
      item_states(c1) == {"FR-1": "planned", "FR-2": "planned", "FR-3": "removed", "FR-4": "in_progress",
                          "FR-5": "uncovered", "AC-1": "planned", "AC-2": "in_progress"}, item_states(c1))
check("coverage: a struck item a closed task traced is not removed_open", not findings(c1, "removed_open"))
check("coverage: counts — FR 4 live, 3 with tasks, 0 done; AC 2/2",
      c1["summary"] == {"FR": {"total": 4, "with_tasks": 3, "done": 0}, "AC": {"total": 2, "with_tasks": 2, "done": 0}},
      c1["summary"])
check("coverage: untraced and other_page tasks", [f["key"] for f in findings(c1, "untraced")] == ["PROJ-1304"]
      and [f["key"] for f in findings(c1, "other_page")] == ["PROJ-1305"]
      and c1["tasks"] == {"traced": 3, "untraced": 1, "other_page": 1, "not_on_page": 0})
check("coverage: no answers, no writes", c1["actions"] == [] and c1["traced"] == [])
rc, c2, _ = cov(page=BEFORE)
check("coverage on the page before: FR-3 done by the closed task", item_states(c2)["FR-3"] == "done")
# an open task on a struck item
st = json.loads(json.dumps(STATE))
st["tasks"][0]["description"] += "\nFR 3"
rc, c3, _ = cov(st=write(json.dumps(st, ensure_ascii=False), ".json"))
check("coverage: an open task tracing a struck item → removed_open",
      [(f["key"], f["id"]) for f in findings(c3, "removed_open")] == [("PROJ-1301", "FR-3")])
st["tasks"][0]["description"] += "\nFR 9"
rc, c4, _ = cov(st=write(json.dumps(st, ensure_ascii=False), ".json"))
check("coverage: an item the page lacks → unknown_item", [f["id"] for f in findings(c4, "unknown_item")] == ["FR-9"])
# a mixed item: one task done, one not → in_progress; all done → done
st = json.loads(json.dumps(STATE))
st["tasks"][2]["description"] += "\nFR 1"
rc, c5, _ = cov(st=write(json.dumps(st, ensure_ascii=False), ".json"))
check("coverage: one task done, one not started → in_progress", item_states(c5)["FR-1"] == "in_progress")
st["tasks"][0]["status_category"] = "done"
rc, c6, _ = cov(st=write(json.dumps(st, ensure_ascii=False), ".json"))
check("coverage: every task closed → done, counted", item_states(c6)["FR-1"] == "done" and c6["summary"]["FR"]["done"] >= 1)
rc, c7, _ = cov(st=state(tasks=[]))
check("coverage: no tasks → every live item uncovered, no_tasks",
      set(item_states(c7).values()) == {"uncovered", "removed"} and findings(c7, "no_tasks"))
rc, c8, _ = cov(page=write("# Нотатка\n"))
check("coverage: no FR table → blocked", c8.get("state") == "blocked" and findings(c8, "no_fr_table"))
B2 = """| № | Блок | Вимоги |
|---|---|---|
| 1 | A | Перший пункт |
"""
st_full = state(tasks=[{"key": "PROJ-1", "status_category": "done",
                        "description": "[x](https://zorg.example/wiki/spaces/SPACE/pages/900100) — FR 1"}])
rc, c9, _ = cov(page=write(B2), st=st_full)
check("coverage: every item done and every task traced → covered", c9.get("state") == "covered", c9)

# the answers
ans = {"PROJ-1304": ["FR 1", "ac-1"]}
rc, a1, _ = cov(answers=ans)
tr = ops(a1, "trace_task")
check("answers: an open untraced task gets one trace_task with only the trace line",
      len(tr) == 1 and tr[0]["key"] == "PROJ-1304" and tr[0]["items"] == ["FR-1", "AC-1"]
      and tr[0]["line"] == "[PROJ-1234.2 - Zorg: збережені картки](https://zorg.example/wiki/spaces/SPACE/pages/900100/PROJ-1234.2) — FR 1; AC-1",
      tr)
check("answers: the answered task counts, no untraced", not findings(a1, "untraced")
      and {"key": "PROJ-1304", "status_category": "new", "via": "answer"} in a1["items"][0]["tasks"])
check("answers: the traced line to keep", a1["traced"] == ["PROJ-1304 FR-1,AC-1"])
check("answers: the written line reads back as the same trace",
      change_sync.trace(tr[0]["line"])[0] == {"FR-1", "AC-1"} and "900100" in change_sync.trace(tr[0]["line"])[1])
st = json.loads(json.dumps(STATE))
st["tasks"][3]["status_category"] = "done"
rc, a2, _ = cov(st=write(json.dumps(st, ensure_ascii=False), ".json"), answers={"PROJ-1304": ["FR-5"]})
check("answers: a closed task is never edited — no trace_task, the answer kept for the note",
      not ops(a2, "trace_task") and a2["traced"] == ["PROJ-1304 FR-5"] and item_states(a2)["FR-5"] == "done")
rc, a3, _ = cov(answers={"PROJ-1304": []})
check("answers: none of this page → not untraced, not counted, no write",
      not findings(a3, "untraced") and not a3["actions"] and a3["tasks"]["not_on_page"] == 1 and a3["traced"] == ["PROJ-1304 none"])
rc, a4, _ = cov(answers={"PROJ-1304": ["FR-3"], "PROJ-1301": ["FR-5"], "PROJ-1999": ["FR-1"]})
bad = {(f["key"], f.get("what", "")) for f in findings(a4, "bad_answer")}
check("answers: a struck item, a task already traced, a key not of the feature → bad_answer, unused",
      {k for k, _ in bad} == {"PROJ-1304", "PROJ-1301", "PROJ-1999"} and not ops(a4, "trace_task") and a4["traced"] == [], bad)
check("a bad answer leaves the task as it was: still untraced, a traced task still counted on its own trace",
      [f["key"] for f in findings(a4, "untraced")] == ["PROJ-1304"] and item_states(a4)["FR-1"] == "planned"
      and a4["tasks"]["traced"] == 3)
check("answers: not JSON / not an item → exit 2", cov(answers={"PROJ-1304": ["Story 1"]})[0] == 2
      and run("coverage", "--page", AFTER, "--state", state(), "--answers", write("[1", ".json"))[0] == 2)

# trace: the note keeps the answers; coverage and plan read them
note = note_copy()
rc, rr, _ = run("record", "--note", note, "--page-id", "900100", "--version", "8", "--after", AFTER)
st_closed = json.loads(json.dumps(STATE))
st_closed["tasks"][3]["status_category"] = "done"
st_closed_f = write(json.dumps(st_closed, ensure_ascii=False), ".json")
afile = write(json.dumps({"PROJ-1304": ["FR-2"]}), ".json")
rc, t1, p = run("trace", "--note", note, "--page", AFTER, "--page-id", "900100", "--answers", afile)
with open(note, encoding="utf-8", newline="") as f:
    tn = f.read()
check("trace: exit 0, traced kept, page_version and fr_sha kept",
      rc == 0 and '    - "PROJ-1304 FR-2"' in tn and "page_version: 8" in tn and "fr_sha:" in tn and tn.count("change_sync:") == 1,
      p.stdout + tn)
rc, t2, _ = cov(st=st_closed_f, note=note)
check("coverage reads the note: the closed task traced via the note, no untraced",
      not findings(t2, "untraced") and {"key": "PROJ-1304", "status_category": "done", "via": "note"} in
      [t for r in t2["items"] if r["id"] == "FR-2" for t in r["tasks"]])
rc, t3, _ = cov(note=note)
check("an open task traced only in the note → trace_unwritten, its trace_task planned again",
      findings(t3, "trace_unwritten") and [a["key"] for a in ops(t3, "trace_task")] == ["PROJ-1304"])
st_closed2 = json.loads(json.dumps(st_closed))
st_closed2["tasks"][0]["description"] = st_closed2["tasks"][0]["description"].replace("FR 1, 2", "FR 1")
rc, t4, _ = plan(before=BEFORE, after=AFTER, st=write(json.dumps(st_closed2, ensure_ascii=False), ".json"), note=note)
check("plan reads the note: the closed task's FR-2 change → its follow-up, no untraced",
      not findings(t4, "untraced") and [a["op"] for a in ops(t4, key="PROJ-1304")] == ["create_task", "link_follow_up"],
      t4.get("actions"))
rc, _, _ = run("record", "--note", note, "--page-id", "900100", "--version", "9", "--after", AFTER)
with open(note, encoding="utf-8", newline="") as f:
    tn2 = f.read()
check("a later record keeps traced", '    - "PROJ-1304 FR-2"' in tn2 and "page_version: 9" in tn2)
rc, _, _ = run("trace", "--note", note, "--page", AFTER, "--page-id", "900100",
               "--answers", write(json.dumps({"PROJ-1304": ["FR-1"], "PROJ-1310": []}), ".json"))
with open(note, encoding="utf-8", newline="") as f:
    tn3 = f.read()
check("trace again: an answer replaces the task's line, a new one is added",
      '"PROJ-1304 FR-1"' in tn3 and '"PROJ-1304 FR-2"' not in tn3 and '"PROJ-1310 none"' in tn3)
check("trace: an item the page does not have → exit 2",
      run("trace", "--note", note, "--page", AFTER, "--page-id", "900100",
          "--answers", write(json.dumps({"PROJ-1304": ["FR-3"]}), ".json"))[0] == 2)
other = note_copy()
run("record", "--note", other, "--page-id", "900777", "--version", "3", "--after", AFTER)
run("trace", "--note", other, "--page", AFTER, "--page-id", "900100", "--answers", afile)
with open(other, encoding="utf-8", newline="") as f:
    on = f.read()
check("trace on a note of another page: a fresh record of this page, nothing of the other kept",
      'page_id: "900100"' in on and "900777" not in on and "page_version" not in on)
rc, t5, _ = cov(st=st_closed_f, note=other)
check("a record with no page_version still reads", not findings(t5, "untraced"))

# ------------------------------------------------------------------ the tasks read by the Epic (v4.28.0)
PAGE_URL = "https://zorg.example/wiki/spaces/SPACE/pages/900100/PROJ-1234.2"
by_epic = [dict(t, labels=["PROJ-1234.2", "frontend"]) for t in STATE["tasks"][:3]] + [
    {"key": "PROJ-1310", "summary": "[BE] Інша фіча епіка", "status": "To Do", "status_category": "new",
     "labels": ["PROJ-1234.9", "backend"], "description": "Без рядка сліду."},
    {"key": "PROJ-1311", "summary": "[BE] Створена вручну", "status": "To Do", "status_category": "new",
     "labels": ["backend"], "description": "## Requirements\n\n[PROJ-1234.2](%s) — FR 4" % PAGE_URL}]
st_epic = state(tasks=by_epic)
rc, e1, _ = plan(st=st_epic)
check("plan: a task of another feature under the Epic is passed over — not untraced, not touched",
      rc == 0 and "PROJ-1310" not in [f.get("key") for f in e1["findings"]] and not ops(e1, key="PROJ-1310"), e1)
check("plan: a task with this page's trace and no label is the feature's — unlabelled, and its item's change reaches it",
      [f["key"] for f in findings(e1, "unlabelled")] == ["PROJ-1311"] and ops(e1, "edit_task", "PROJ-1311"), e1)
rc, e2, _ = cov(st=st_epic)
check("coverage: the same — PROJ-1311 counted and unlabelled, PROJ-1310 not a task of the feature",
      [f["key"] for f in findings(e2, "unlabelled")] == ["PROJ-1311"]
      and not any(f.get("key") == "PROJ-1310" for f in e2["findings"])
      and any(x["key"] == "PROJ-1311" for r_ in e2["items"] if r_["id"] == "FR-4" for x in r_["tasks"]), e2)
check("a state without labels reads as before (the tasks were found by the label)",
      not findings(plan()[1], "unlabelled"))
check("labels that are not a list of strings → exit 2",
      plan(st=state(tasks=[dict(STATE["tasks"][0], labels="frontend")]))[0] == 2)

# ------------------------------------------------------------------ schema
errs = change_sync.check_protocol(ROOT)
check("check_protocol: clean on the tree", errs == [], errs)
orig_f = change_sync.FINDINGS
change_sync.FINDINGS = orig_f + ("extra",)
check("check_protocol: a finding the protocol lacks is named",
      any("FINDINGS" in e for e in change_sync.check_protocol(ROOT)))
change_sync.FINDINGS = orig_f
orig_c = change_sync.COV_STATES
change_sync.COV_STATES = orig_c + ("blocked_item",)
check("check_protocol: a coverage state the protocol lacks is named",
      any("COV_STATES" in e for e in change_sync.check_protocol(ROOT)))
change_sync.COV_STATES = orig_c

shutil.rmtree(TMP, ignore_errors=True)
print("\n%s — %d failed" % ("GREEN ✅" if not fails else "RED ❌", fails))
sys.exit(1 if fails else 0)
