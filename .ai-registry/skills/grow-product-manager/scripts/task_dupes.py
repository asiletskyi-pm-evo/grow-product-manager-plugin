#!/usr/bin/env python3
"""task_dupes.py — what already exists, before a task is created (references/task-dupes-protocol.md, since v4.28.0).

  check    each task a run is about to create (the draft) against the tasks Jira already holds (the state): a task of
           the same work type that already carries every item the draft names is `exists` — not created; one that
           carries some of them cuts the draft to the rest (`partly`); a task that may be the same one — a task of the
           feature with no trace, or a summary of the same or a similar name — is a question (`ask`), never a guess;
           a draft met twice in one batch is created once (`twice`); with the PM's answers (`--answers`) a question
           becomes `exists` or `new`. The items come from the task's trace line (`## Requirements` — `FR n, m`,
           references/change-sync-protocol.md §3) and the note's `change_sync.traced`, never from its words
  schema   the results, verdicts, findings and commands the protocol must agree with (check 37)

What was read from Jira comes in a JSON state file (`--state`) and the planned tasks in a JSON draft file (`--draft`),
never on the command line: a summary or a description is read text. Every command ends with one `DUPES_RESULT {json}`
line. Stdlib only (Python 3.9). Exit 0; 2 for a wrong argument, or a file, a state, a draft or a note that does not
read. Writes nothing.
"""
import argparse, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import note_table as nt  # noqa: E402  — protocol tables
import change_sync as cs  # noqa: E402  — the trace, the note's record, norm, ids

RESULTS = ("clear", "found", "ask")
VERDICTS = ("new", "exists", "partly", "ask", "twice")
FINDINGS = ("unlabelled", "bad_answer")
COMMANDS = ("check", "schema")
WORK_TYPES = ("FE", "BE", "Android", "iOS", "Design", "Analytics", "QA", "DevOps")

# task-creator's work-type fields (skills/task-creator/references/task-format.md): the label, the issue type, the tag
LABEL_TYPE = {"frontend": "FE", "backend": "BE", "android": "Android", "ios": "iOS", "design": "Design",
              "analytics": "Analytics", "qa": "QA", "devops": "DevOps"}
TAG = re.compile(r"^\s*\[([^\[\]]{1,30})\]\s*")
QUALIFIER = re.compile(r"^(?:grooming|a/?b[ -]?test|a/b_test)$")
WORD = re.compile(r"\w+")
MIN_SIMILAR = 6                                   # a shorter name is never «similar» by containment
JACCARD = 0.6                                     # words in common over words in all — at least 3 words each


class Bad(Exception):
    pass


def result(**kw):
    print("DUPES_RESULT " + json.dumps(kw, ensure_ascii=False))


def work_type(text):
    """FE, BE, … from a tag `[BE]`, a label or an issue type; '' when none."""
    t = (text or "").strip().casefold()
    for w in WORK_TYPES:
        if t == w.casefold():
            return w
    return LABEL_TYPE.get(t, "")


def type_of(task):
    """A task's work type: its summary's tag first, then its labels, then its issue type."""
    s = task["summary"]
    m = TAG.match(s)
    while m:                                          # «[TEAM] [BE] …»: a team's tag before the work type's
        if work_type(m.group(1)):
            return work_type(m.group(1))
        s = s[m.end():]
        m = TAG.match(s)
    for lab in task["labels"] or []:
        if work_type(lab):
            return work_type(lab)
    return work_type(task["issuetype"])


def core(summary):
    """A summary as matched: no tags in brackets, no Grooming / A/B Test qualifiers, cs.norm()."""
    s = cs.norm(summary)
    while True:
        m = TAG.match(s)
        if not m:
            break
        s = s[m.end():].lstrip(" -")
    parts = [p.strip() for p in re.split(r"\s+-\s+", s)]
    parts = [p for p in parts if p and not QUALIFIER.match(p)]
    return " - ".join(parts).strip(" -")


def same_name(a, b):
    a, b = core(a), core(b)
    return bool(a) and a == b


def similar(a, b):
    """Two names where one holds the other as whole words, or most words in common — a doubt to ask about."""
    a, b = core(a), core(b)
    if not a or not b or a == b:
        return False
    short, long_ = (a, b) if len(a) <= len(b) else (b, a)
    if len(short) >= MIN_SIMILAR and re.search(r"(?<!\w)%s(?!\w)" % re.escape(short), long_):
        return True
    wa, wb = set(WORD.findall(a)), set(WORD.findall(b))
    if len(wa) < 3 or len(wb) < 3:
        return False
    return len(wa & wb) / len(wa | wb) >= JACCARD


# ------------------------------------------------------------------ input
def read_json(path, what):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except OSError as e:
        raise Bad("%s does not read: %s" % (what, e.strerror or type(e).__name__))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise Bad("%s is not JSON" % what)


def _str(v, what, limit=255, required=False):
    return cs._str(v, what, limit, required)


def _ids(v, what):
    if v is None:
        return []
    if not isinstance(v, list) or not all(isinstance(i, str) and cs.ITEM.match(i) for i in v):
        raise Bad("%s is not a list of item ids (FR-n, AC-n)" % what)
    return sorted(set(v), key=cs._order)


def load_state(path):
    st = read_json(path, "the state")
    if not isinstance(st, dict):
        raise Bad("the state is not a JSON object")
    page = st.get("page") or {}
    if not isinstance(page, dict):
        raise Bad("page is not an object")
    pid = _str(page.get("id"), "page.id", 20)
    if pid and not cs.PAGE_ID.match(pid):
        raise Bad("page.id is not a page id")
    out = {"page_id": pid, "feature_code": _str(st.get("feature_code"), "feature_code", 60), "tasks": []}
    tasks = st.get("tasks", [])
    if not isinstance(tasks, list):
        raise Bad("tasks is not a list")
    seen = set()
    for i, t in enumerate(tasks):
        if not isinstance(t, dict):
            raise Bad("tasks[%d] is not an object" % i)
        key = _str(t.get("key"), "tasks[%d].key" % i, 40, True)
        if not cs.ISSUE_KEY.match(key):
            raise Bad("tasks[%d].key is not an issue key" % i)
        if key in seen:
            raise Bad("tasks[%d].key %s is in the state twice" % (i, key))
        seen.add(key)
        cat = _str(t.get("status_category"), "tasks[%d].status_category" % i, 40)
        if cat and cat not in cs.CATEGORIES:
            raise Bad("tasks[%d].status_category is not one of %s" % (i, "|".join(cs.CATEGORIES)))
        labels = t.get("labels")                     # absent: not read — the task counts as the feature's
        if labels is not None and (not isinstance(labels, list) or not all(isinstance(x, str) for x in labels)):
            raise Bad("tasks[%d].labels is not a list of strings" % i)
        out["tasks"].append({"key": key, "summary": _str(t.get("summary"), "tasks[%d].summary" % i),
                             "issuetype": _str(t.get("issuetype"), "tasks[%d].issuetype" % i, 60),
                             "labels": labels, "status_category": cat or "indeterminate",
                             "description": _str(t.get("description"), "tasks[%d].description" % i, 100000)})
    return out


def load_draft(path):
    d = read_json(path, "the draft")
    if isinstance(d, dict):
        d = d.get("tasks")
    if not isinstance(d, list) or not d:
        raise Bad("the draft has no tasks")
    out, seen = [], set()
    for i, t in enumerate(d):
        if not isinstance(t, dict):
            raise Bad("draft[%d] is not an object" % i)
        did = _str(t.get("id"), "draft[%d].id" % i, 40) or "d%d" % (i + 1)
        if did in seen:
            raise Bad("draft[%d].id %s is in the draft twice" % (i, did))
        seen.add(did)
        wt = _str(t.get("work_type"), "draft[%d].work_type" % i, 20)
        if wt and not work_type(wt):
            raise Bad("draft[%d].work_type is not one of %s" % (i, "|".join(WORK_TYPES)))
        summary = _str(t.get("summary"), "draft[%d].summary" % i, 255, True)
        if not wt:
            wt = type_of({"summary": summary, "labels": [], "issuetype": ""})
        out.append({"id": did, "work_type": work_type(wt), "summary": summary,
                    "items": _ids(t.get("items"), "draft[%d].items" % i)})
    return out


def load_answers(path):
    if not path:
        return {}
    a = read_json(path, "the answers")
    if not isinstance(a, dict):
        raise Bad("the answers are not a JSON object")
    for k, v in a.items():
        if not isinstance(v, str) or not (v == "new" or cs.ISSUE_KEY.match(v)):
            raise Bad("answers[%s] is neither an issue key nor «new»" % k)
    return a


# ------------------------------------------------------------------ check
def _match(t, why, items=None):
    m = {"key": t["key"], "summary": t["summary"], "status_category": t["status_category"], "why": why}
    if items:
        m["items"] = sorted(items, key=cs._order)
    return m


def check(st, draft, rec, answers):
    findings, rows = [], []
    noted = rec.get("traced", {}) if st["page_id"] and rec.get("page_id") == st["page_id"] else {}
    code = st["feature_code"]
    known = []                                            # (task, its work type, its items, of the feature)
    for t in st["tasks"]:
        ids, pages = cs.trace(t["description"])
        if pages and st["page_id"] and st["page_id"] not in pages:
            ids, mine = set(), False                      # another page's numbers: not this feature's items
        else:
            if not ids:
                ids = set(noted.get(t["key"], []))
            labelled = t["labels"] is None or bool(code) and code in t["labels"]
            mine = labelled or bool(pages) or not code
            if pages and code and not labelled:
                findings.append({"finding": "unlabelled", "key": t["key"], "label": code})
        known.append((t, type_of(t), ids, mine))
    made = []                                             # drafts this batch already keeps
    for d in draft:
        row = {"id": d["id"], "work_type": d["work_type"], "summary": d["summary"], "items": d["items"],
               "verdict": "new", "matches": []}
        twin = next((m for m in made if m["work_type"] == d["work_type"] and (
            same_name(m["summary"], d["summary"]) or (d["items"] and m["items"] == d["items"]
                                                      and similar(m["summary"], d["summary"])))), None)
        if twin:
            row.update(verdict="twice", twin=twin["id"])
            rows.append(row)
            continue
        want = set(d["items"])
        full, part, doubt = [], [], []
        for t, wt, ids, mine in known:
            if d["work_type"] and wt and wt != d["work_type"]:
                continue
            same_type = bool(d["work_type"]) and wt == d["work_type"]
            if want and ids & want and same_type:
                if want <= ids:
                    if same_name(t["summary"], d["summary"]) or similar(t["summary"], d["summary"]):
                        full.append(_match(t, "trace", ids & want))
                    else:
                        doubt.append(_match(t, "trace_other_name", ids & want))
                else:
                    part.append(_match(t, "trace", ids & want))
            elif same_name(t["summary"], d["summary"]):
                sure = (same_type or not d["work_type"]) and (not want or not ids)
                (full if sure else doubt).append(_match(t, "same_name"))
            elif similar(t["summary"], d["summary"]):
                doubt.append(_match(t, "similar_name"))
            elif mine and same_type and not ids:
                doubt.append(_match(t, "untraced"))
        left = sorted(want - set().union(*[set(m["items"]) for m in part]), key=cs._order) if part else []
        if full:
            row.update(verdict="exists", matches=full)
        elif part and not left:                           # several tasks carry its items between them
            row.update(verdict="exists", matches=part)
        elif part:
            row.update(verdict="partly", matches=part + doubt, items_left=left)
        elif doubt:
            row.update(verdict="ask", matches=doubt)
        ans = answers.get(d["id"])
        if ans is not None and row["verdict"] == "ask":
            if ans == "new":
                row.update(verdict="new", answered="new")
            elif any(m["key"] == ans for m in row["matches"]):
                row.update(verdict="exists", matches=[m for m in row["matches"] if m["key"] == ans], answered=ans)
            else:
                findings.append({"finding": "bad_answer", "id": d["id"], "key": ans,
                                 "what": "not one of the tasks asked about"})
        elif ans is not None:
            findings.append({"finding": "bad_answer", "id": d["id"], "key": ans, "what": "nothing was asked"})
        rows.append(row)
        if row["verdict"] in ("new", "partly", "ask"):
            made.append(row)
    for k in sorted(set(answers) - {d["id"] for d in draft}):
        findings.append({"finding": "bad_answer", "id": k, "key": answers[k], "what": "not a task of the draft"})
    verdicts = {r["verdict"] for r in rows}
    state = "ask" if "ask" in verdicts else ("found" if verdicts - {"new"} else "clear")
    counts = {v: sum(r["verdict"] == v for r in rows) for v in VERDICTS}
    return {"state": state, "tasks": rows, "counts": counts, "findings": findings,
            "create": [r["id"] for r in rows if r["verdict"] in ("new", "partly")]}


def cmd_check(a):
    st = load_state(a.state)
    try:
        rec = cs.read_record(a.note)
    except cs.Bad as e:
        raise Bad(str(e))
    out = check(st, load_draft(a.draft), rec, load_answers(a.answers))
    result(ok=True, **out)
    return 0


def cmd_schema(_a):
    result(ok=True, results=list(RESULTS), verdicts=list(VERDICTS), findings=list(FINDINGS),
           commands=list(COMMANDS), work_types=list(WORK_TYPES))
    return 0


def check_protocol(root):
    """Errors for validate-consistency.sh check 37 — the protocol, the script and the skills that run it agree."""
    errs, texts = [], {}
    cites = ("skills/task-creator/SKILL.md", "references/change-sync-protocol.md",
             "skills/meeting-processor/references/chaining.md", "skills/focus-advisor/SKILL.md")
    for rel in ("references/task-dupes-protocol.md",) + cites:
        try:
            with open(os.path.join(root, rel), encoding="utf-8") as fh:
                texts[rel] = fh.read()
        except OSError:
            errs.append("%s is missing" % rel)
    proto = texts.get("references/task-dupes-protocol.md")
    if proto is None:
        return errs
    for rel in cites:
        if rel in texts and "task-dupes-protocol.md" not in texts[rel]:
            errs.append("%s does not cite references/task-dupes-protocol.md" % rel)
    if "task_dupes.py" not in texts.get("skills/task-creator/SKILL.md", "task_dupes.py"):
        errs.append("skills/task-creator/SKILL.md does not name scripts/task_dupes.py")
    for head, header, names, what in (
            ("3. Verdicts", r"\| Verdict \| What \|", VERDICTS, "VERDICTS"),
            ("3. Verdicts", r"\| Result \| What \|", RESULTS, "RESULTS"),
            ("3. Verdicts", r"\| Finding \| What \|", FINDINGS, "FINDINGS"),
            ("5. The script", r"\| Command \| What \|", COMMANDS, "COMMANDS")):
        sec = nt.section(proto, head)
        if what == "COMMANDS":
            rows = [nt.cmd_name(r[0]) for r in nt.table_after(sec, header)]
        else:
            rows = [nt.tick(r[0]) or "?" for r in nt.table_after(sec, header)]
        if rows != list(names):
            errs.append("task-dupes-protocol.md §%s: %s ≠ task_dupes.py %s %s" % (
                head.split(".")[0], "|".join(rows) or "(no table)", what, "|".join(names)))
    return errs


def main(argv=None):
    ap = argparse.ArgumentParser(prog="task_dupes.py", description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("check")
    p.add_argument("--state", required=True)
    p.add_argument("--draft", required=True)
    p.add_argument("--note")
    p.add_argument("--answers")
    sub.add_parser("schema")
    try:
        a = ap.parse_args(argv)
    except SystemExit as e:
        return 2 if e.code else 0
    try:
        return {"check": cmd_check, "schema": cmd_schema}[a.cmd](a)
    except (Bad, cs.Bad) as e:
        result(ok=False, error=str(e))
        return 2


if __name__ == "__main__":
    sys.exit(main())
