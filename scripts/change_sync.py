#!/usr/bin/env python3
"""change_sync.py — the change sync's planner: from a requirements page and its changed draft to the delta of its
numbered items and the writes it brings to the page and the feature's Jira tasks (references/change-sync-protocol.md,
since v4.20.0).

  plan     the delta of the functional requirements (FR) and acceptance criteria (AC) between the page as it is
           (`--before`) and the draft (`--after`) — changed, added, removed, renumbered — the tasks that trace an
           affected item, and what each gets by its status: a task not started is edited, a task in progress gets a
           comment and its edit is held for its own yes, a closed task is never edited — a follow-up task is created;
           an item no task traces gets a new task; nothing planned twice, and a second run without a change is empty
  record   the note's field `change_sync` (page_id, page_version, fr_sha, pending, traced, recorded) after the writes —
           what was left unwritten is `pending`, and the next run plans only that (publications.write_field)
  coverage (since v4.24.0) every item of the page with the tasks that trace it and how far they are — uncovered,
           planned, in progress, done, removed; the tasks that name no item; with the PM's answers (`--answers`) the
           trace line each open task gets (only that line), a closed task's answer kept in the note, never in Jira
  trace    (since v4.24.0) the PM's answers into the note's `change_sync.traced`, the other fields kept — the trace of a
           task whose description cannot carry it (a closed task), read by `coverage` and `plan` alike
  schema   the states, operations, findings, fields and commands the protocol must agree with (check 34)

The page and the draft come as files (markdown or the HTML a page read returns); what was read from Jira comes in a
JSON state file (`--state`), never on the command line: a summary or a description is read text. Every command ends
with one `SYNC_RESULT {json}` line. Stdlib only (Python 3.9). Exit 0; 2 for a wrong argument, a file, a state or a
note that does not read; 1 when the note cannot be written.
"""
import argparse, datetime, hashlib, html.parser, json, os, re, sys, unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import note_table as nt  # noqa: E402  — reading a note, markdown table cells, protocol tables
import publications as pub  # noqa: E402  — write_field

STATES = ("in_sync", "changes", "pending", "blocked")
KINDS = ("changed", "added", "removed", "renumbered")
OPS = ("update_page", "edit_task", "comment_task", "create_task", "link_follow_up", "trace_task")
FINDINGS = ("no_fr_table", "duplicate_id", "renumbered", "removed_shipped", "untraced", "other_page", "page_edited",
            "ac_untraced", "no_tasks", "pending_gone", "unlabelled")
FIELDS = ("page_id", "page_version", "fr_sha", "pending", "traced", "recorded")
COMMANDS = ("plan", "record", "coverage", "trace", "schema")
COV_RESULTS = ("covered", "gaps", "blocked")       # coverage: the page as a whole
COV_STATES = ("uncovered", "planned", "in_progress", "done", "removed")   # coverage: one item
COV_FINDINGS = ("untraced", "other_page", "unknown_item", "removed_open", "trace_unwritten", "bad_answer", "no_tasks",
                "unlabelled")
CATEGORIES = ("new", "indeterminate", "done")         # Jira's status categories: to do, in progress, done

ISSUE_KEY = re.compile(r"^[A-Z][A-Z0-9]{0,19}-\d{1,9}$")
PAGE_ID = re.compile(r"^\d{1,20}$")
SHA = re.compile(r"^[0-9a-f]{64}$")
ITEM = re.compile(r"^(FR|AC)-\d+(?:\.\d+)*$")
FR_CELL = re.compile(r"^(?:FR[\s\-–]*)?(\d+(?:\.\d+)*)\.?$", re.I)
AC_CELL = re.compile(r"^AC[\s\-–]?(\d+)$", re.I)
NUM_HEAD = {"№", "#", "no", "no.", "n", "nr", "fr", "id", "номер"}
REQ_HEAD = re.compile(r"requirement|вимог|требован", re.I)
BLOCK_HEAD = re.compile(r"block|module|theme|блок|модул|тем", re.I)
STRUCK = re.compile(r"^\s*~~.*~~\s*(?:\(.*\))?\s*$|^\s*<(?:s|del|strike)>", re.S)
FR_REF = re.compile(r"\bFR[\s\-–:]*(\d+(?:\.\d+)*(?:\s*(?:,|;|і|та|and|&)\s*(?:FR[\s\-–]*)?\d+(?:\.\d+)*)*)")
AC_REF = re.compile(r"\bAC[\s\-–]?(\d+)\b")
PAGE_REF = re.compile(r"/pages/(\d{1,20})(?:[/?#]|\b)|[?&]pageId=(\d{1,20})")
MAX_TEXT = 500


class Bad(Exception):
    pass


def result(**kw):
    print("SYNC_RESULT " + json.dumps(kw, ensure_ascii=False))


def norm(s):
    """An item's text as compared: markup and links' targets dropped, NFKC, case folded, dashes and quotes unified,
    runs of white space as one space."""
    s = unicodedata.normalize("NFKC", str(s or ""))
    s = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", s)
    s = re.sub(r"[*_`]+", "", s)
    s = re.sub(r"[‐-―−]", "-", s)
    s = re.sub(r"[‘’‚‛′`]", "'", s)
    s = re.sub(r"[“”„‟«»″]", '"', s)
    return re.sub(r"\s+", " ", s).strip().casefold()


def clip(s):
    s = re.sub(r"\s+", " ", str(s or "")).strip()
    return s if len(s) <= MAX_TEXT else s[:MAX_TEXT - 1] + "…"


# ------------------------------------------------------------------ the page's tables
class _Tables(html.parser.HTMLParser):
    """Every <table> of an HTML page as rows of cell texts (a header row included)."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tables, self._rows, self._row, self._cell, self._depth, self._strike = [], None, None, None, 0, 0

    def handle_starttag(self, tag, attrs):
        if tag == "table":
            self._depth += 1
            if self._depth == 1:
                self._rows = []
        elif self._depth == 1 and tag == "tr":
            self._row = []
        elif self._depth == 1 and tag in ("td", "th") and self._row is not None:
            self._cell = []
        elif tag in ("s", "del", "strike") and self._cell is not None:
            self._cell.append("~~")
        elif tag in ("br", "p", "li") and self._cell is not None:
            self._cell.append(" ")

    def handle_endtag(self, tag):
        if tag == "table":
            if self._depth == 1 and self._rows is not None:
                self.tables.append(self._rows)
                self._rows = None
            self._depth = max(0, self._depth - 1)
        elif self._depth == 1 and tag in ("td", "th") and self._cell is not None and self._row is not None:
            self._row.append(re.sub(r"\s+", " ", "".join(self._cell)).strip())
            self._cell = None
        elif self._depth == 1 and tag == "tr" and self._row is not None and self._rows is not None:
            self._rows.append(self._row)
            self._row = None
        elif tag in ("s", "del", "strike") and self._cell is not None:
            self._cell.append("~~")

    def handle_data(self, data):
        if self._cell is not None:
            self._cell.append(data)


def raw_tables(text):
    """[[row cells]] of every table — markdown tables, and the <table>s of an HTML body."""
    out = []
    for _, lines in nt.tables(text):
        rows = [nt.cells(ln) for ln in lines]
        out.append([r for r in rows if not nt.is_separator(r)])
    if "<table" in text.lower():
        p = _Tables()
        try:
            p.feed(text)
            p.close()
        except Exception:                            # an HTML body that does not parse: its markdown tables only
            return out
        out.extend(p.tables)
    return out


def items(text):
    """{item id: {"text", "block", "struck"}} of the page's FR table(s) and AC rows; raises Bad on an id met twice.
    An FR table has a number column first and a requirements column; an AC row starts with `AC-N`."""
    found, has_fr = {}, False
    for rows in raw_tables(text):
        if not rows:
            continue
        head = [norm(c) for c in rows[0]]
        req = next((i for i, c in enumerate(head) if REQ_HEAD.search(c)), None)
        if head and head[0] in NUM_HEAD and req not in (None, 0):
            has_fr = True
            blk = next((i for i, c in enumerate(head) if i not in (0, req) and BLOCK_HEAD.search(c)), None)
            for r in rows[1:]:
                m = FR_CELL.match(r[0].strip()) if r else None
                if not m or len(r) <= req:
                    continue
                _put(found, "FR-" + m.group(1), r[req], r[blk] if blk is not None and blk < len(r) else "")
        for r in rows:
            m = AC_CELL.match(r[0].strip()) if r else None
            if m and len(r) > 1:
                _put(found, "AC-" + m.group(1), " | ".join(c for c in r[1:] if c), "")
    return found, has_fr


def _put(found, iid, text, block):
    if iid in found:
        raise Bad("%s is in the page twice" % iid)
    found[iid] = {"text": text.strip(), "block": block.strip(), "struck": bool(STRUCK.match(text or ""))}


def fr_fingerprint(its):
    """sha256 of the items as they read — id, block and text, struck rows included — in id order."""
    rows = ["%s\t%s\t%s" % (k, norm(v["block"]), norm(v["text"])) for k, v in sorted(its.items(), key=_order)]
    return hashlib.sha256("\n".join(rows).encode("utf-8")).hexdigest()


def _order(kv):
    k = kv[0] if isinstance(kv, tuple) else kv
    t, n = k.split("-", 1)
    return (0 if t == "FR" else 1, [int(x) for x in n.split(".")])


# ------------------------------------------------------------------ the delta
def delta(before, after):
    """[{id, kind, before, after, new_id?}] — an item unchanged by id and text is not in it; a text that moved to
    another id is `renumbered`; a row struck through on the draft is `removed` (the number kept, protocol §4)."""
    b = {k: v for k, v in before.items() if not v["struck"]}
    a = {k: v for k, v in after.items() if not v["struck"]}
    same = {k for k in b if k in a and norm(a[k]["text"]) == norm(b[k]["text"]) and norm(a[k]["block"]) == norm(b[k]["block"])}
    left_b = [k for k in sorted(b, key=_order) if k not in same]
    left_a = [k for k in sorted(a, key=_order) if k not in same]
    out = []
    for k in list(left_b):                               # the same text under another id of the same table
        t = norm(b[k]["text"])
        hit = next((x for x in left_a if x != k and x.split("-")[0] == k.split("-")[0] and norm(a[x]["text"]) == t), None)
        if hit:
            out.append({"id": k, "kind": "renumbered", "before": clip(b[k]["text"]), "after": clip(a[hit]["text"]),
                        "new_id": hit})
            left_b.remove(k)
            left_a.remove(hit)
    for k in list(left_b):
        if k in left_a:
            out.append({"id": k, "kind": "changed", "before": clip(b[k]["text"]), "after": clip(a[k]["text"])})
            left_b.remove(k)
            left_a.remove(k)
    for k in left_b:
        out.append({"id": k, "kind": "removed", "before": clip(b[k]["text"]), "after": ""})
    for k in left_a:
        out.append({"id": k, "kind": "added", "before": "", "after": clip(a[k]["text"])})
    return sorted(out, key=lambda d: _order(d["id"]))


# ------------------------------------------------------------------ inputs
def read_file(path, what):
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except OSError as e:
        raise Bad("%s does not read: %s" % (what, e.strerror or type(e).__name__))
    except UnicodeDecodeError:
        raise Bad("%s is not UTF-8 text" % what)


def _str(v, what, limit=255, required=False):
    if v is None or v == "":
        if required:
            raise Bad("%s is missing" % what)
        return ""
    if not isinstance(v, (str, int)) or isinstance(v, bool):
        raise Bad("%s is not a string" % what)
    v = str(v)
    if len(v) > limit:
        raise Bad("%s is longer than %d characters" % (what, limit))
    return v


def load_state(path):
    try:
        st = json.loads(read_file(path, "the state"))
    except json.JSONDecodeError:
        raise Bad("the state is not JSON")
    if not isinstance(st, dict):
        raise Bad("the state is not a JSON object")
    page = st.get("page")
    if not isinstance(page, dict):
        raise Bad("page is missing")
    pid = _str(page.get("id"), "page.id", 20, True)
    if not PAGE_ID.match(pid):
        raise Bad("page.id is not a page id")
    ver = page.get("version")
    if ver is not None and (isinstance(ver, bool) or not isinstance(ver, int) or ver < 1):
        raise Bad("page.version is not a version number")
    out = {"page": {"id": pid, "url": _str(page.get("url"), "page.url", 2000), "version": ver,
                    "title": _str(page.get("title"), "page.title")},
           "feature_code": _str(st.get("feature_code"), "feature_code", 60), "tasks": []}
    tasks = st.get("tasks", [])
    if not isinstance(tasks, list):
        raise Bad("tasks is not a list")
    seen = set()
    for i, t in enumerate(tasks):
        if not isinstance(t, dict):
            raise Bad("tasks[%d] is not an object" % i)
        key = _str(t.get("key"), "tasks[%d].key" % i, 40, True)
        if not ISSUE_KEY.match(key):
            raise Bad("tasks[%d].key is not an issue key" % i)
        if key in seen:
            raise Bad("tasks[%d].key %s is in the state twice" % (i, key))
        seen.add(key)
        cat = _str(t.get("status_category"), "tasks[%d].status_category" % i, 40)
        if cat and cat not in CATEGORIES:
            raise Bad("tasks[%d].status_category is not one of %s" % (i, "|".join(CATEGORIES)))
        labels = t.get("labels")                         # absent: not read — the task was found by the label
        if labels is not None and (not isinstance(labels, list) or not all(isinstance(x, str) for x in labels)):
            raise Bad("tasks[%d].labels is not a list of strings" % i)
        out["tasks"].append({"key": key, "summary": _str(t.get("summary"), "tasks[%d].summary" % i),
                             "labels": labels,
                             "status": _str(t.get("status"), "tasks[%d].status" % i, 60),
                             "status_category": cat or "indeterminate",
                             "description": _str(t.get("description"), "tasks[%d].description" % i, 100000)})
    return out


def trace(desc):
    """(the item ids a task's description names, the page ids its trace lines link) — `FR 3`, `FR-3, 5`, `AC-2`."""
    ids = set()
    for m in FR_REF.finditer(desc or ""):
        for n in re.findall(r"\d+(?:\.\d+)*", m.group(1)):
            ids.add("FR-" + n)
    for n in AC_REF.findall(desc or ""):
        ids.add("AC-" + n)
    pages = set()                                         # only the trace line's link says whose numbers these are:
    for line in (desc or "").split("\n"):                # a concept or a design page linked elsewhere is not it
        if FR_REF.search(line):
            pages |= {a or b for a, b in PAGE_REF.findall(line)}
    return ids, pages


def of_feature(t, st, pages, findings):
    """Whether a task read by the Epic (`parent = …`, since v4.28.0) is this feature's: it carries the feature's label,
    or its trace line links this page — then `unlabelled`, the label to add. A task with neither is another
    feature's and is passed over in silence. A task whose labels were not read was found by the label."""
    code = st["feature_code"]
    if not code or t.get("labels") is None or code in t["labels"]:
        return True
    if st["page"]["id"] in pages:
        findings.append({"finding": "unlabelled", "key": t["key"], "label": code})
        return True
    return False


def feature_tasks(st, findings):
    """The state with only this feature's tasks (of_feature)."""
    return dict(st, tasks=[t for t in st["tasks"] if of_feature(t, st, trace(t["description"])[1], findings)])


# ------------------------------------------------------------------ the record in the note
def read_record(note):
    """The note's `change_sync` field ({} when none): page_id, page_version, fr_sha, pending [{key, op, items}],
    traced {key: [item ids]} (an empty list: the PM said the task implements no item of the page)."""
    if not note:
        return {}
    try:
        _, fm, _ = nt.read_note(note)
    except nt.Bad as e:
        raise Bad(str(e))
    m = re.search(r"^change_sync[ \t]*:[ \t]*\n((?:[ \t]+\S.*\n?)+)", fm, re.M)
    if not m:
        return {}
    rec, in_list = {"pending": [], "traced": {}}, None
    for line in m.group(1).split("\n"):
        mm = re.match(r"^[ \t]+(page_id|page_version|fr_sha|recorded)[ \t]*:[ \t]*\"?([^\"]*?)\"?[ \t]*$", line)
        if mm:
            rec[mm.group(1)], in_list = mm.group(2), None
            continue
        lm = re.match(r"^[ \t]+(pending|traced)[ \t]*:[ \t]*$", line)
        if lm:
            in_list = lm.group(1)
            continue
        pm = re.match(r"^[ \t]+-[ \t]*\"?([^\"]*?)\"?[ \t]*$", line)
        if in_list == "pending" and pm:
            p = parse_pending(pm.group(1))
            if p:
                rec["pending"].append(p)
        elif in_list == "traced" and pm:
            t = parse_traced(pm.group(1))
            if t:
                rec["traced"][t[0]] = t[1]
    if rec.get("page_id") and not PAGE_ID.match(rec["page_id"]):
        rec.pop("page_id")
    if rec.get("page_version"):
        rec["page_version"] = int(rec["page_version"]) if rec["page_version"].isdigit() else None
    if rec.get("fr_sha") and not SHA.match(rec["fr_sha"]):
        rec.pop("fr_sha")
    return rec


def parse_traced(s):
    """`KEY FR-3,AC-2` or `KEY none` → (key, [ids]), or None."""
    parts = s.split()
    if len(parts) != 2 or not ISSUE_KEY.match(parts[0]):
        return None
    if parts[1] == "none":
        return parts[0], []
    ids = parts[1].split(",")
    if not all(ITEM.match(i) for i in ids):
        return None
    return parts[0], sorted(set(ids), key=_order)


def traced_line(key, ids):
    return "%s %s" % (key, ",".join(ids) if ids else "none")


def parse_pending(s):
    """`KEY op FR-3:changed,AC-2:added` (KEY `-` for a task to create) → {key, op, items}, or None."""
    parts = s.split()
    if len(parts) != 3 or parts[1] not in OPS[1:4]:
        return None
    key, op = parts[0], parts[1]
    if key != "-" and not ISSUE_KEY.match(key) or key == "-" and op != "create_task":
        return None
    its = []
    for x in parts[2].split(","):
        iid, _, kind = x.partition(":")
        if not ITEM.match(iid) or kind not in KINDS:
            return None
        its.append({"id": iid, "kind": kind})
    return {"key": key, "op": op, "items": its}


def pending_line(p):
    return "%s %s %s" % (p["key"], p["op"], ",".join("%s:%s" % (i["id"], i["kind"]) for i in p["items"]))


# ------------------------------------------------------------------ plan
def by_status(task, its):
    """The writes for one task whose traced items changed — by its status category (protocol §5)."""
    cat = task["status_category"]
    if cat == "new":
        return [{"op": "edit_task", "key": task["key"], "items": its}]
    if cat == "indeterminate":
        return [{"op": "comment_task", "key": task["key"], "items": its},
                {"op": "edit_task", "key": task["key"], "items": its, "held": True}]
    return [{"op": "create_task", "key": "$new", "follows": task["key"], "items": its},
            {"op": "link_follow_up", "key": "$new", "follows": task["key"]}]


def plan(st, before_text, after_text, rec):
    findings, actions = [], []
    try:
        before, has_b = items(before_text)
        after, has_a = items(after_text)
    except Bad as e:
        return {"state": "blocked", "delta": [], "actions": [], "findings": [{"finding": "duplicate_id", "what": str(e)}]}
    if not has_b or not has_a:
        side = "the page" if not has_b else "the draft"
        return {"state": "blocked", "delta": [], "actions": [],
                "findings": [{"finding": "no_fr_table", "what": "%s has no numbered functional requirements table" % side}]}
    page = st["page"]
    if rec.get("page_id") and rec["page_id"] != page["id"]:
        rec = {}                                         # a record of another page: not this page's history
    if rec.get("page_version") and page["version"] and page["version"] > rec["page_version"] \
            and rec.get("fr_sha") and rec["fr_sha"] != fr_fingerprint(before):
        findings.append({"finding": "page_edited", "since": rec["page_version"], "version": page["version"]})
    d = delta(before, after)
    for x in d:
        if x["kind"] == "renumbered":
            findings.append({"finding": "renumbered", "id": x["id"], "new_id": x["new_id"]})
    if d:
        actions.append({"op": "update_page", "page_id": page["id"],
                        "reasons": sorted({x["kind"] for x in d}, key=KINDS.index), "history_row": True})

    st = feature_tasks(st, findings)
    affected = {x["id"]: x["kind"] for x in d if x["kind"] != "added"}
    per_task, traced, mine = {}, set(), []
    for t in st["tasks"]:
        ids, pages = trace(t["description"])
        if pages and page["id"] not in pages:
            findings.append({"finding": "other_page", "key": t["key"]})
            continue
        answered = rec.get("traced", {})
        if not ids:                                       # the PM's answer kept in the note (a closed task's trace)
            ids = set(answered.get(t["key"], []))
        if not ids:
            if affected and t["key"] not in answered:
                findings.append({"finding": "untraced", "key": t["key"], "summary": t["summary"]})
            continue
        traced |= ids
        mine.append((t, ids))
    carried = set()                                       # items an open task carries: a closed one needs no follow-up
    for t, ids in mine:
        if t["status_category"] != "done":
            carried |= ids
    for t, ids in mine:
        hit = [{"id": i, "kind": affected[i]} for i in sorted(ids & set(affected), key=_order)]
        if t["status_category"] == "done":
            hit = [h for h in hit if h["id"] not in carried]
            if any(h["kind"] == "removed" for h in hit):
                findings.append({"finding": "removed_shipped", "key": t["key"],
                                 "ids": [h["id"] for h in hit if h["kind"] == "removed"]})
        if hit:
            per_task[t["key"]] = hit
    tasks = {t["key"]: t for t in st["tasks"]}
    new_items = [{"id": x["id"], "kind": "added"} for x in d if x["kind"] == "added" and x["id"].startswith("FR-")]
    for x in d:
        if x["kind"] == "added" and x["id"].startswith("AC-"):
            findings.append({"finding": "ac_untraced", "id": x["id"]})
    comment_only = set()
    for p in rec.get("pending", []):                      # what the last run left unwritten
        if p["key"] == "-":
            new_items += [i for i in p["items"] if i not in new_items]
        elif p["key"] in tasks:
            if p["op"] == "comment_task" and p["key"] not in per_task:
                comment_only.add(p["key"])                # its held edit was already put to the PM once
            cur = per_task.setdefault(p["key"], [])
            cur += [i for i in p["items"] if i not in cur]
        else:
            findings.append({"finding": "pending_gone", "key": p["key"]})
    for key in sorted(per_task):
        ops = by_status(tasks[key], sorted(per_task[key], key=lambda i: _order(i["id"])))
        if key in comment_only and tasks[key]["status_category"] == "indeterminate":
            ops = [o for o in ops if o["op"] == "comment_task"]
        actions += ops
    known = {k for k, v in before.items() if not v["struck"]}   # an id renumbering freed is new, whoever traced it
    new_items = [i for i in new_items if i["id"] not in traced or i["id"] in known]
    if new_items:
        actions.append({"op": "create_task", "key": "$new", "follows": None,
                        "items": sorted(new_items, key=lambda i: _order(i["id"]))})
    if (d or rec.get("pending")) and not st["tasks"]:
        findings.append({"finding": "no_tasks", "feature_code": st["feature_code"]})
    for a in actions:                                     # the line `record --pending` keeps when this write fails
        if a["op"] in ("edit_task", "comment_task", "create_task") and not a.get("held"):
            owner = a["key"] if a["key"] != "$new" else (a.get("follows") or "-")
            a["pending"] = pending_line({"key": owner, "op": a["op"], "items": a["items"]})
    state = "changes" if d else ("pending" if rec.get("pending") else "in_sync")
    return {"state": state, "delta": d, "actions": actions, "findings": findings, "fr_sha": fr_fingerprint(after)}


def cmd_plan(a):
    st = load_state(a.state)
    rec = read_record(a.note)
    out = plan(st, read_file(a.before, "the page (--before)"), read_file(a.after, "the draft (--after)"), rec)
    result(ok=True, **out)
    return 0


def cmd_record(a):
    if not PAGE_ID.match(a.page_id or ""):
        raise Bad("--page-id is not a page id")
    if a.version < 1:
        raise Bad("--version is not a version number")
    try:
        its, has = items(read_file(a.after, "the draft (--after)"))
    except Bad:
        raise
    if not has:
        raise Bad("the draft has no numbered functional requirements table")
    pending = []
    if a.pending:
        try:
            raw = json.loads(read_file(a.pending, "--pending"))
        except json.JSONDecodeError:
            raise Bad("--pending is not JSON")
        if not isinstance(raw, list):
            raise Bad("--pending is not a list")
        for i, s in enumerate(raw):
            p = parse_pending(s) if isinstance(s, str) else None
            if not p:
                raise Bad("--pending[%d] is not `KEY op ITEM:kind,…`" % i)
            pending.append(pending_line(p))
    prior = read_record(a.note)
    traced = prior.get("traced", {}) if prior.get("page_id") == a.page_id else {}
    vals = {"page_id": a.page_id, "page_version": str(a.version), "fr_sha": fr_fingerprint(its)}
    return write_record(a.note, vals, pending, traced)


def write_record(note, vals, pending, traced):
    """The field `change_sync` of protocol §7 in the note's frontmatter — every other byte kept."""
    try:
        text, _, _ = nt.read_note(note)
    except nt.Bad as e:
        raise Bad(str(e))
    vals = dict(vals, recorded=datetime.date.today().isoformat())
    lines_t = [traced_line(k, v) for k, v in sorted(traced.items())]

    def block(eol):
        lines = ["change_sync:", '  page_id: "%s"' % vals["page_id"]]
        if vals.get("page_version"):
            lines.append("  page_version: %s" % vals["page_version"])
        if vals.get("fr_sha"):
            lines.append('  fr_sha: "%s"' % vals["fr_sha"])
        if pending:
            lines.append("  pending:")
            lines += ['    - "%s"' % p for p in pending]
        if lines_t:
            lines.append("  traced:")
            lines += ['    - "%s"' % t for t in lines_t]
        lines.append("  recorded: %s" % vals["recorded"])
        return eol.join(lines) + eol

    try:
        pub.write_field(note, text, False, "change_sync", block)
    except OSError as e:
        result(ok=False, error="the note cannot be written: %s" % (e.strerror or type(e).__name__))
        return 1
    result(ok=True, note=note, pending=pending, traced=lines_t, **vals)
    return 0


# ------------------------------------------------------------------ coverage (since v4.24.0)
def load_answers(path):
    """The PM's answers {task key: [item ids]} — an empty list: the task implements no item of this page."""
    if not path:
        return {}
    try:
        raw = json.loads(read_file(path, "--answers"))
    except json.JSONDecodeError:
        raise Bad("--answers is not JSON")
    if not isinstance(raw, dict):
        raise Bad("--answers is not a JSON object of task keys")
    out = {}
    for k, v in raw.items():
        if not isinstance(k, str) or not ISSUE_KEY.match(k):
            raise Bad("--answers: %r is not an issue key" % (k,))
        if not isinstance(v, list) or not all(isinstance(i, str) for i in v):
            raise Bad("--answers[%s] is not a list of item ids" % k)
        ids = [re.sub(r"^(FR|AC)[\s\-–]*", r"\1-", i.strip().upper()) for i in v]
        bad = [i for i in ids if not ITEM.match(i)]
        if bad:
            raise Bad("--answers[%s]: %s is not FR-n or AC-n" % (k, bad[0]))
        out[k] = sorted(set(ids), key=_order)
    return out


def trace_text(page, ids):
    """The `## Requirements` line a task gets (task-creator's form): `[title](url) — FR 1, 2; AC-1`."""
    fr = [i.split("-", 1)[1] for i in ids if i.startswith("FR-")]
    ac = [i for i in ids if i.startswith("AC-")]
    parts = []
    if fr:
        parts.append("FR " + ", ".join(fr))
    if ac:
        parts.append(", ".join(ac))
    head = "[%s](%s)" % (page["title"] or page["id"], page["url"]) if page["url"] else (page["title"] or page["id"])
    return "%s — %s" % (head, "; ".join(parts))


def coverage(st, page_text, rec, answers):
    """Every item of the page with the tasks that trace it (protocol §11); the trace writes the answers bring."""
    try:
        its, has = items(page_text)
    except Bad as e:
        return {"state": "blocked", "items": [], "actions": [], "findings": [{"finding": "duplicate_id", "what": str(e)}]}
    if not has:
        return {"state": "blocked", "items": [], "actions": [],
                "findings": [{"finding": "no_fr_table", "what": "the page has no numbered functional requirements table"}]}
    page = st["page"]
    noted = rec.get("traced", {}) if rec.get("page_id") == page["id"] else {}
    findings, actions, by_item, counts = [], [], {k: [] for k in its}, {"traced": 0, "untraced": 0, "other_page": 0,
                                                                         "not_on_page": 0}
    st = feature_tasks(st, findings)
    for t in st["tasks"]:
        key, cat = t["key"], t["status_category"]
        ids, pages = trace(t["description"])
        if pages and page["id"] not in pages:
            findings.append({"finding": "other_page", "key": key})
            counts["other_page"] += 1
            continue
        via, ans = "description", answers.get(key)
        if ans is not None:                               # a bad answer is not used: the task reads as if unanswered
            unknown = [i for i in ans if i not in its or its[i]["struck"]]
            if unknown:
                findings.append({"finding": "bad_answer", "key": key, "ids": unknown})
                ans = None
            elif ids and set(ids) != set(ans):            # an answer never overrides a trace the task already carries
                findings.append({"finding": "bad_answer", "key": key, "ids": ans, "what": "the task already names items"})
                ans = None
        if ans is not None:
            if not ids:
                ids, via = set(ans), "answer"
                if ans and cat != "done":
                    actions.append({"op": "trace_task", "key": key, "items": ans, "line": trace_text(page, ans)})
        elif not ids and key in noted:
            ids, via = set(noted[key]), "note"
            if ids and cat != "done":
                findings.append({"finding": "trace_unwritten", "key": key})
                actions.append({"op": "trace_task", "key": key, "items": sorted(ids, key=_order),
                                "line": trace_text(page, sorted(ids, key=_order))})
        if not ids:
            if ans is not None or key in noted:
                counts["not_on_page"] += 1
            else:
                findings.append({"finding": "untraced", "key": key, "summary": t["summary"]})
                counts["untraced"] += 1
            continue
        counts["traced"] += 1
        for i in sorted(ids, key=_order):
            if i not in its:
                findings.append({"finding": "unknown_item", "key": key, "id": i})
                continue
            by_item[i].append({"key": key, "status_category": cat, "via": via})
            if its[i]["struck"] and cat != "done":
                findings.append({"finding": "removed_open", "key": key, "id": i})
    rows, summary = [], {"FR": {"total": 0, "with_tasks": 0, "done": 0}, "AC": {"total": 0, "with_tasks": 0, "done": 0}}
    for i in sorted(its, key=_order):
        tasks = by_item[i]
        cats = {x["status_category"] for x in tasks}
        if its[i]["struck"]:
            state = "removed"
        elif not tasks:
            state = "uncovered"
        elif cats == {"done"}:
            state = "done"
        elif cats == {"new"}:
            state = "planned"
        else:
            state = "in_progress"
        if state != "removed":
            s = summary[i.split("-")[0]]
            s["total"] += 1
            s["with_tasks"] += state != "uncovered"
            s["done"] += state == "done"
        rows.append({"id": i, "text": clip(its[i]["text"]), "block": its[i]["block"], "state": state, "tasks": tasks})
    keys = {t["key"] for t in st["tasks"]}
    for k in sorted(answers):
        if k not in keys:
            findings.append({"finding": "bad_answer", "key": k, "ids": answers[k], "what": "not a task of the feature"})
    if not st["tasks"]:
        findings.append({"finding": "no_tasks", "feature_code": st["feature_code"]})
    gaps = any(r["state"] == "uncovered" for r in rows) or counts["untraced"] or any(
        f["finding"] in ("unknown_item", "removed_open", "bad_answer", "trace_unwritten") for f in findings)
    noted_out = dict(noted)
    for k, v in answers.items():                           # what `trace` keeps: every accepted answer
        if not any(f["finding"] == "bad_answer" and f["key"] == k for f in findings):
            noted_out[k] = v
    return {"state": "gaps" if gaps else "covered", "items": rows, "summary": summary, "tasks": counts,
            "actions": actions, "findings": findings,
            "traced": [traced_line(k, v) for k, v in sorted(noted_out.items()) if k in answers]}


def cmd_coverage(a):
    st = load_state(a.state)
    out = coverage(st, read_file(a.page, "the page (--page)"), read_record(a.note), load_answers(a.answers))
    result(ok=True, **out)
    return 0


def cmd_trace(a):
    """The PM's answers into `change_sync.traced`; the record's other fields kept when it is this page's."""
    if not PAGE_ID.match(a.page_id or ""):
        raise Bad("--page-id is not a page id")
    answers = load_answers(a.answers)
    if not answers:
        raise Bad("--answers is empty")
    its, has = items(read_file(a.page, "the page (--page)"))
    if not has:
        raise Bad("the page has no numbered functional requirements table")
    for k, ids in answers.items():
        for i in ids:
            if i not in its or its[i]["struck"]:
                raise Bad("--answers[%s]: %s is not a live item of the page" % (k, i))
    prior = read_record(a.note)
    same = prior.get("page_id") == a.page_id
    traced = dict(prior.get("traced", {})) if same else {}
    traced.update(answers)
    vals = {"page_id": a.page_id}
    if same:
        if prior.get("page_version"):
            vals["page_version"] = str(prior["page_version"])
        if prior.get("fr_sha"):
            vals["fr_sha"] = prior["fr_sha"]
    pending = [pending_line(p) for p in prior.get("pending", [])] if same else []
    return write_record(a.note, vals, pending, traced)


def cmd_schema(_a):
    result(ok=True, states=list(STATES), kinds=list(KINDS), ops=list(OPS), findings=list(FINDINGS),
           fields=list(FIELDS), commands=list(COMMANDS), coverage_results=list(COV_RESULTS),
           coverage_states=list(COV_STATES), coverage_findings=list(COV_FINDINGS))
    return 0


def check_protocol(root):
    """Errors for validate-consistency.sh check 34 — the protocol, the script and the skills that cite it agree."""
    errs, texts = [], {}
    cites = ("skills/requirements-creator/SKILL.md", "skills/task-creator/SKILL.md", "skills/meeting-processor/SKILL.md")
    for rel in ("references/change-sync-protocol.md",) + cites:
        try:
            with open(os.path.join(root, rel), encoding="utf-8") as fh:
                texts[rel] = fh.read()
        except OSError:
            errs.append("%s is missing" % rel)
    proto = texts.get("references/change-sync-protocol.md")
    if proto is None:
        return errs
    for rel in cites:
        if rel in texts and "change-sync-protocol.md" not in texts[rel]:
            errs.append("%s does not cite references/change-sync-protocol.md" % rel)
    for head, header, names, what in (
            ("3. The delta", r"\| Kind \| What \|", KINDS, "KINDS"),
            ("4. States", r"\| State \| What \|", STATES, "STATES"),
            ("4. States", r"\| Finding \| What \|", FINDINGS, "FINDINGS"),
            ("6. Writes", r"\| Operation \| v2 call \|", OPS, "OPS"),
            ("7. The second run", r"\| Field \| What \|", FIELDS, "FIELDS"),
            ("10. The script", r"\| Command \| What \|", COMMANDS, "COMMANDS"),
            ("11. Coverage", r"\| Result \| What \|", COV_RESULTS, "COV_RESULTS"),
            ("11. Coverage", r"\| Item state \| What \|", COV_STATES, "COV_STATES"),
            ("11. Coverage", r"\| Coverage finding \| What \|", COV_FINDINGS, "COV_FINDINGS")):
        sec = nt.section(proto, head)
        if what == "COMMANDS":
            rows = [nt.cmd_name(r[0]) for r in nt.table_after(sec, header)]
        else:
            rows = [nt.tick(r[0]) or "?" for r in nt.table_after(sec, header)]
        if rows != list(names):
            errs.append("change-sync-protocol.md §%s: %s ≠ change_sync.py %s %s" % (
                head.split(".")[0], "|".join(rows) or "(no table)", what, "|".join(names)))
    return errs


def main(argv=None):
    ap = argparse.ArgumentParser(prog="change_sync.py", description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("plan")
    p.add_argument("--before", required=True)
    p.add_argument("--after", required=True)
    p.add_argument("--state", required=True)
    p.add_argument("--note")
    p = sub.add_parser("record")
    p.add_argument("--note", required=True)
    p.add_argument("--page-id", required=True)
    p.add_argument("--version", type=int, required=True)
    p.add_argument("--after", required=True)
    p.add_argument("--pending")
    p = sub.add_parser("coverage")
    p.add_argument("--page", required=True)
    p.add_argument("--state", required=True)
    p.add_argument("--note")
    p.add_argument("--answers")
    p = sub.add_parser("trace")
    p.add_argument("--note", required=True)
    p.add_argument("--page", required=True)
    p.add_argument("--page-id", required=True)
    p.add_argument("--answers", required=True)
    sub.add_parser("schema")
    try:
        a = ap.parse_args(argv)
    except SystemExit as e:
        return 2 if e.code else 0
    try:
        return {"plan": cmd_plan, "record": cmd_record, "coverage": cmd_coverage, "trace": cmd_trace,
                "schema": cmd_schema}[a.cmd](a)
    except Bad as e:
        result(ok=False, error=str(e))
        return 2


if __name__ == "__main__":
    sys.exit(main())
