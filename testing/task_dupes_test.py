#!/usr/bin/env python3
"""TC-dupes-4280 — scripts/task_dupes.py, the check for tasks already there (v4.28.0, references/task-dupes-protocol.md).

Fictional «Zorg» feature PROJ-1234.2 (testing/fixtures/change-sync/state.json) in a temp folder:
- the verdicts: a task of the same work type carrying every item → `exists` (a closed one too); some of them →
  `partly` with the rest; the feature's task of the same type with no trace → `ask`; the same task twice in one
  batch → `twice`; another work type with the same items → `new`; the create list holds only `new` and `partly`;
- the second run: the batch run again after its tasks were created → every task `exists`, nothing to create;
- names: a team's tag before the work type and the Grooming / A/B Test qualifiers do not count; the same items under
  another summary → `ask`; a summary with no work type (an action item) — the same name `exists`, a similar one `ask`,
  another `new`; a task of no work type with the same name as two drafts of two types → `ask` for both;
- the Epic read: another feature's task (its label, no trace) is not asked about; a task with this page's trace and no
  feature label → `unlabelled`; the note's `change_sync.traced` gives a closed task its items;
- the answers: a key asked about → `exists`, «new» → `new`, any other → `bad_answer` and the question stays;
- input: read text from files only; a state or a draft that does not read, a bad work type, a bad answer → exit 2;
- schema: check 37's check_protocol is clean on the tree and names a drift.
Stdlib only; run from the repo root:

  env -u GROW_PM_CONTEXT_PATH -u GROW_PM_PROVIDER_PATHS python3 testing/task_dupes_test.py
"""
import json, os, shutil, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, "scripts", "task_dupes.py")
FIX = os.path.join(ROOT, "testing", "fixtures", "change-sync")
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import task_dupes  # noqa: E402

fails = 0


def check(name, cond, detail=""):
    global fails
    fails += not cond
    print(("✅" if cond else "❌"), name, ("" if cond else "-> " + str(detail)[:900]))


TMP = tempfile.mkdtemp(prefix="task-dupes-")
with open(os.path.join(FIX, "state.json"), encoding="utf-8") as f:
    STATE = json.load(f)
PAGE = "https://zorg.example/wiki/spaces/SPACE/pages/900100/PROJ-1234.2"
n = [0]


def write(obj, ext=".json"):
    n[0] += 1
    path = os.path.join(TMP, "f%d%s" % (n[0], ext))
    with open(path, "w", encoding="utf-8") as f:
        f.write(obj if isinstance(obj, str) else json.dumps(obj, ensure_ascii=False))
    return path


def run(*args):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GROW_PM_")}
    env["HOME"] = TMP
    p = subprocess.run([sys.executable, SCRIPT] + list(args), capture_output=True, text=True, env=env)
    res = {}
    for line in p.stdout.splitlines():
        if line.startswith("DUPES_RESULT "):
            res = json.loads(line[len("DUPES_RESULT "):])
    return p.returncode, res, p


def dupes(draft, st=None, note=None, answers=None):
    args = ["check", "--state", write(st if st is not None else STATE), "--draft", write({"tasks": draft})]
    if note:
        args += ["--note", note]
    if answers is not None:
        args += ["--answers", write(answers)]
    return run(*args)


def v(res):
    return {t["id"]: t["verdict"] for t in res.get("tasks", [])}


def task(res, did):
    return next(t for t in res["tasks"] if t["id"] == did)


def keys(res, did):
    return [m["key"] for m in task(res, did)["matches"]]


def tr(*frs):
    return "## Requirements\n\n[PROJ-1234.2](%s) — FR %s" % (PAGE, ", ".join(str(x) for x in frs))


BATCH = [{"id": "be", "work_type": "BE", "summary": "[BE] Збереження картки", "items": ["FR-3"]},
         {"id": "fe", "work_type": "FE", "summary": "[FE] Список збережених карток", "items": ["FR-1", "FR-2", "FR-5"]},
         {"id": "an", "work_type": "Analytics", "summary": "[Analytics] Покриття подій", "items": []},
         {"id": "fe2", "work_type": "FE", "summary": "[FE] Список збережених карток", "items": ["FR-1", "FR-2", "FR-5"]},
         {"id": "ios", "work_type": "iOS", "summary": "[iOS] Список збережених карток", "items": ["FR-1"]}]

# ------------------------------------------------------------------ the verdicts
rc, r, p = dupes(BATCH)
check("check: exit 0, state ask", rc == 0 and r.get("state") == "ask", p.stdout + p.stderr)
check("verdicts: BE exists (closed), FE partly, Analytics ask, FE twice, iOS new",
      v(r) == {"be": "exists", "fe": "partly", "an": "ask", "fe2": "twice", "ios": "new"}, v(r))
check("exists names the closed task with its status", keys(r, "be") == ["PROJ-1303"]
      and task(r, "be")["matches"][0]["status_category"] == "done", task(r, "be"))
check("partly: cut to the item no task carries, the task holding the rest named",
      task(r, "fe")["items_left"] == ["FR-5"] and "PROJ-1301" in keys(r, "fe"), task(r, "fe"))
check("ask: the feature's task of the same type with no trace", keys(r, "an") == ["PROJ-1304"]
      and task(r, "an")["matches"][0]["why"] == "untraced", task(r, "an"))
check("twice names the first of the pair", task(r, "fe2").get("twin") == "fe")
check("create: only new and partly", r["create"] == ["fe", "ios"], r["create"])
check("another feature's page: its BE task is not this BE draft's", "PROJ-1305" not in keys(r, "be"))
check("counts", r["counts"] == {"new": 1, "exists": 1, "partly": 1, "ask": 1, "twice": 1}, r["counts"])

# ------------------------------------------------------------------ the second run
made = json.loads(json.dumps(STATE))
made["tasks"] += [{"key": "PROJ-1320", "summary": "[FE] Список збережених карток", "status_category": "new",
                   "description": tr(5)},
                  {"key": "PROJ-1321", "summary": "[iOS] Список збережених карток", "status_category": "new",
                   "description": tr(1)}]
rc, r2, _ = dupes([b for b in BATCH if b["id"] != "an"], st=made)
check("second run: every task already there, nothing to create",
      r2.get("state") == "found" and r2["create"] == [] and set(v(r2).values()) <= {"exists", "twice"}, r2)
check("second run: FE is exists by the two tasks that carry its items between them",
      v(r2)["fe"] == "exists" and keys(r2, "fe") == ["PROJ-1301", "PROJ-1320"], task(r2, "fe"))

# ------------------------------------------------------------------ names
team = {"page": {"id": "900100"}, "feature_code": "PROJ-1234.2", "tasks": [
    {"key": "PROJ-1401", "summary": "[TEAM] [BE] - A/B Test - Різновиди на картці", "labels": ["PROJ-1234.2"],
     "status_category": "indeterminate", "description": tr(8, 9)},
    {"key": "PROJ-1402", "summary": "[BE] API лічильника", "labels": ["PROJ-1234.2", "backend"],
     "status_category": "new", "description": tr(10, 11)}]}
rc, r3, _ = dupes([{"id": "b1", "work_type": "BE", "summary": "[BE] - Grooming - A/B Test - Різновиди на картці",
                    "items": ["FR-8", "FR-9"]},
                   {"id": "f1", "work_type": "FE", "summary": "[FE] - A/B Test - Різновиди на картці",
                    "items": ["FR-8", "FR-9"]},
                   {"id": "b2", "work_type": "BE", "summary": "[BE] Різновиди: бекенд вікна", "items": ["FR-10", "FR-11"]}],
                  st=team)
check("a team's tag and the qualifiers do not count: the BE draft exists",
      v(r3)["b1"] == "exists" and keys(r3, "b1") == ["PROJ-1401"], task(r3, "b1"))
check("the same items, another work type: new", v(r3)["f1"] == "new", task(r3, "f1"))
check("the same items under another summary: ask, never a guess",
      v(r3)["b2"] == "ask" and task(r3, "b2")["matches"][0]["why"] == "trace_other_name", task(r3, "b2"))

acts = {"page": {}, "feature_code": "", "tasks": [
    {"key": "PROJ-1501", "summary": "Узгодити ліміт різновидів з дизайном", "status_category": "new",
     "description": ""},
    {"key": "PROJ-1502", "summary": "Zorg checkout", "status_category": "new", "description": ""}]}
rc, r4, _ = dupes([{"id": "a1", "summary": "Узгодити ліміт різновидів з дизайном"},
                   {"id": "a2", "summary": "Узгодити ліміт різновидів"},
                   {"id": "a3", "summary": "Підготувати звіт за спринт"}], st=acts)
check("an action item: the same name exists, a similar one asks, another is new",
      v(r4) == {"a1": "exists", "a2": "ask", "a3": "new"}, v(r4))
check("similar_name is the reason", task(r4, "a2")["matches"][0]["why"] == "similar_name", task(r4, "a2"))

bare = {"page": {}, "feature_code": "", "tasks": [
    {"key": "PROJ-1601", "summary": "Збережені картки", "status_category": "new", "description": ""}]}
rc, r5, _ = dupes([{"id": "x1", "work_type": "FE", "summary": "[FE] Збережені картки"},
                   {"id": "x2", "work_type": "BE", "summary": "[BE] Збережені картки"}], st=bare)
check("a task of no work type with the drafts' name: a question for each type, never exists for both",
      v(r5) == {"x1": "ask", "x2": "ask"}, v(r5))

# ------------------------------------------------------------------ the Epic read, the note
epic = {"page": {"id": "900100"}, "feature_code": "PROJ-1234.2", "tasks": [
    {"key": "PROJ-1701", "summary": "[BE] Ліміти тарифів", "labels": ["PROJ-1234.9", "backend"],
     "status_category": "new", "description": "Без сліду."},
    {"key": "PROJ-1702", "summary": "[FE] Форма картки", "labels": ["frontend"],
     "status_category": "new", "description": tr(6)},
    {"key": "PROJ-1703", "summary": "[BE] Збереження картки", "labels": ["PROJ-1234.2", "backend"],
     "status_category": "done", "description": "Закрита задача без рядка сліду."}]}
rc, r6, _ = dupes([{"id": "b", "work_type": "BE", "summary": "[BE] Видалення картки", "items": ["FR-7"]},
                   {"id": "f", "work_type": "FE", "summary": "[FE] Форма картки", "items": ["FR-6"]}], st=epic)
check("another feature's task under the Epic (its label, no trace) is not asked about",
      "PROJ-1701" not in keys(r6, "b"), task(r6, "b"))
check("this page's trace without the feature's label: unlabelled, and still the feature's",
      [f["key"] for f in r6["findings"] if f["finding"] == "unlabelled"] == ["PROJ-1702"] and v(r6)["f"] == "exists",
      r6)
check("the feature's closed BE task with no trace: asked about", keys(r6, "b") == ["PROJ-1703"], task(r6, "b"))
note = write("---\ntype: requirements\nchange_sync:\n  page_id: \"900100\"\n  traced:\n    - \"PROJ-1703 FR-7\"\n---\n\n# x\n",
             ".md")
rc, r7, _ = dupes([{"id": "b", "work_type": "BE", "summary": "[BE] Збереження картки", "items": ["FR-7"]}],
                  st=epic, note=note)
check("the note's traced gives a closed task its items: exists", v(r7) == {"b": "exists"}
      and task(r7, "b")["matches"][0]["why"] == "trace", r7)

# ------------------------------------------------------------------ the answers
rc, a1, _ = dupes(BATCH, answers={"an": "PROJ-1304"})
check("an answer naming the task asked about → exists, state found", v(a1)["an"] == "exists"
      and a1["state"] == "found" and task(a1, "an").get("answered") == "PROJ-1304", a1)
rc, a2, _ = dupes(BATCH, answers={"an": "new"})
check("«new» → new, created", v(a2)["an"] == "new" and "an" in a2["create"], a2)
rc, a3, _ = dupes(BATCH, answers={"an": "PROJ-1301", "ios": "new", "zz": "new"})
bad = {(f["id"], f["what"]) for f in a3["findings"] if f["finding"] == "bad_answer"}
check("a key not asked about, an answer to nothing asked, an id not in the draft: bad_answer, the question stays",
      v(a3)["an"] == "ask" and bad == {("an", "not one of the tasks asked about"), ("ios", "nothing was asked"),
                                       ("zz", "not a task of the draft")}, a3)

# ------------------------------------------------------------------ input
check("a state that is not JSON → exit 2",
      run("check", "--state", write("{oops", ".json"), "--draft", write({"tasks": BATCH}))[0] == 2)
check("a draft with no tasks → exit 2", dupes([])[0] == 2)
check("a work type that is not one → exit 2", dupes([{"summary": "[X] y", "work_type": "Backend-ish"}])[0] == 2)
check("an item that is not an id → exit 2", dupes([{"summary": "[BE] y", "items": ["8"]}])[0] == 2)
check("an answer that is neither a key nor new → exit 2", dupes(BATCH, answers={"an": "yes"})[0] == 2)
check("a key that is not a key → exit 2",
      dupes(BATCH, st=dict(STATE, tasks=[dict(STATE["tasks"][0], key="proj 1")]))[0] == 2)
rc, sc, _ = run("schema")
check("schema lists the verdicts", rc == 0 and sc.get("verdicts") == list(task_dupes.VERDICTS))

# ------------------------------------------------------------------ check 37
errs = task_dupes.check_protocol(ROOT)
check("check_protocol: clean on the tree", errs == [], errs)
orig = task_dupes.VERDICTS
task_dupes.VERDICTS = orig + ("maybe",)
check("check_protocol: a verdict the protocol lacks is named",
      any("VERDICTS" in e for e in task_dupes.check_protocol(ROOT)))
task_dupes.VERDICTS = orig

shutil.rmtree(TMP, ignore_errors=True)
print("\n%s — %d failed" % ("GREEN ✅" if not fails else "RED ❌", fails))
sys.exit(1 if fails else 0)
