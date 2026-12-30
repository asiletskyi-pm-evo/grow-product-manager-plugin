#!/usr/bin/env python3
"""hypothesis_bank.py — the hypothesis bank: one record per hypothesis, from the day it came in to its decision and
what became of it (references/hypothesis-bank-protocol.md, since v4.30.0).

  add         rows of hypotheses (a research, a brainstorm, a CJM run, a feedback triage, an old list) against the bank:
              `new` gets an id and waits for a decision; one already there is `exists` and only gains the new source;
              a similar title is a question (`ask`), never a guess; a row with no title, no source or no «because» is
              `refused`; the same row twice in one batch is taken once (`twice`)
  decide      the team's decisions — `taken`, `deferred`, `rejected`, or back `to_decide` — each with who decided, the
              day and the reason; a rejection names its reason class, a deferral the day to come back
  link        what a hypothesis is tied to: epic, tasks, its page, the feature page, flag, experiment, decision record,
              the test's one-line result, what is missing for a decision, a research with its state and finding
  sync        the derived statuses (`planned`, `in_progress`, `shipped`) from the state of the linked tasks; a decision
              of the team (`deferred`, `rejected`) is never overwritten — a conflict is a finding
  place-set   where the team's place is: its kind, its link, the folder of the hypothesis pages, the team's own
              column names
  place-rows  a team place read back as rows: a database's CSV read, its column names mapped to the bank's fields
  take        the team's place against the bank: status changes made there become decisions (checked like `decide`),
              text edits come back as edits, a row the bank does not know is named — nothing is deleted
  rows        the bank as rows for a place — labels in the user's language — and, against the place's current rows,
              what to add and which cells to change; never a row to delete
  queue       the first queue of a decision session: waiting for a decision, no task, the highest ICE first
  stale       what waits too long: a deferral whose day has come, `taken` with no task, a research that runs on,
              a shipped test with no result, a hypothesis undecided for months
  summary     counts by status and area, the changes since a day, the task keys a sync must read
  page        one hypothesis's page as markdown — the statement, the evidence, the decision, what came next
  schema      the statuses, reason classes, verdicts, findings, signals, fields and commands the protocol must agree
              with (check 39)

Whatever was read — rows, decisions, links, the tasks' state, a place — comes in a JSON or CSV file, never on the
command line: a title or a reason is read text. A command that changes the bank is a dry run until `--write`; the file
is then replaced atomically and the version before it kept beside it as `<file>.prev`. Every command ends with one
`BANK_RESULT {json}` line. Stdlib only (Python 3.9). Exit 0; 2 for a wrong argument or a file that does not read;
1 when the bank cannot be written.
"""
import argparse, csv, datetime, io, json, os, re, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import note_table as nt  # noqa: E402  — page-safe text, table rows, protocol tables
import change_sync as cs  # noqa: E402  — norm
import ctx_never as cn  # noqa: E402  — a secret is never put on a page

SCHEMA = "hypothesis-bank/1"
STATUSES = ("to_decide", "taken", "planned", "in_progress", "shipped", "deferred", "rejected")
HUMAN = ("taken", "deferred", "rejected")            # a person's decision; `to_decide` again is a decision too
DERIVED = ("planned", "in_progress", "shipped")      # read from the tasks, never typed
REASONS = ("test", "data", "research", "duplicate", "other_team", "strategy", "cost", "outdated")
VERDICTS = ("new", "exists", "ask", "refused", "twice")
RESULTS = ("clear", "found", "ask", "partial", "nothing")
PLACE_KINDS = ("confluence-database", "confluence-page", "publication")
FINDINGS = ("no_title", "no_source", "no_because", "bad_ice", "bad_decision", "bad_answer", "unknown_id",
            "bad_status", "no_owner", "no_reason", "no_revisit", "bad_duplicate", "no_change", "open_tasks",
            "incomplete", "twice", "bad_key", "bad_link", "bad_research", "unknown_field", "task_unread",
            "tasks_dropped", "no_tasks", "status_conflict", "decided_by_task", "no_result", "derived_edited",
            "hidden_text", "new_in_place", "missing_in_place", "foreign_row")
SIGNALS = ("revisit_due", "taken_no_task", "research_long", "no_result", "undecided")
RESEARCH_KINDS = ("data", "users", "market", "funnel", "walkthrough", "debate")
RESEARCH_STATES = ("running", "done", "dropped")
FIELDS = ("id", "title", "if", "then", "because", "status", "area", "ice", "ice_scale", "evidence", "sources",
          "missing", "epic", "tasks", "page", "feature_page", "flag", "experiment", "research", "result", "reason",
          "reason_class", "revisit", "decided_by", "decided", "duplicate_of", "decision_ref", "incomplete", "added",
          "history")
COMMANDS = ("add", "decide", "link", "sync", "place-set", "place-rows", "take", "rows", "queue", "stale", "summary", "page",
            "schema")

SCALES = (10, 100, 1000)
PREFIX = re.compile(r"^[^\W\d_]{1,4}$")
ISSUE_KEY = re.compile(r"^[A-Z][A-Z0-9]{0,19}-\d{1,9}$")
DAY = re.compile(r"^\d{4}-\d{2}-\d{2}$")
URL = re.compile(r"^https://[^\s<>\"']{4,2000}$")
WORD = re.compile(r"\w+")
MIN_SIMILAR = 12                                   # a shorter title is never «similar» by containment
JACCARD = 0.6                                      # words in common over words in all — at least 3 words each
CATEGORY = {"todo": "todo", "to do": "todo", "new": "todo", "in_progress": "in_progress",
            "in progress": "in_progress", "indeterminate": "in_progress", "done": "done"}
DAYS = {"taken_no_task": 14, "research_long": 30, "undecided": 90}

# The words of a place, by language: statuses, reason classes, columns (references/hypothesis-bank-protocol.md §7).
STATUS_LABEL = {
    "uk": {"to_decide": "На рішення", "taken": "Беремо", "planned": "Заплановано", "in_progress": "В роботі",
           "shipped": "Реалізовано", "deferred": "Відкладено", "rejected": "Не беремо"},
    "en": {"to_decide": "To decide", "taken": "Taken", "planned": "Planned", "in_progress": "In progress",
           "shipped": "Shipped", "deferred": "Deferred", "rejected": "Not taken"},
}
REASON_LABEL = {
    "uk": {"test": "тест", "data": "дані", "research": "дослідження", "duplicate": "дубль",
           "other_team": "інша команда", "strategy": "не наш фокус", "cost": "задорого", "outdated": "застаріла"},
    "en": {"test": "test", "data": "data", "research": "research", "duplicate": "duplicate",
           "other_team": "another team", "strategy": "not our focus", "cost": "too costly", "outdated": "outdated"},
}
COLUMNS = (("id", {"uk": "№", "en": "No"}), ("title", {"uk": "Гіпотеза", "en": "Hypothesis"}),
           ("status", {"uk": "Статус", "en": "Status"}), ("area", {"uk": "Зона", "en": "Area"}),
           ("ice", {"uk": "ICE", "en": "ICE"}), ("ice_scale", {"uk": "Шкала ICE", "en": "ICE scale"}),
           ("evidence", {"uk": "Доказ", "en": "Evidence"}), ("epic", {"uk": "Епік", "en": "Epic"}),
           ("tasks", {"uk": "Задачі", "en": "Tasks"}), ("page", {"uk": "Сторінка", "en": "Page"}),
           ("reason", {"uk": "Чому такий статус", "en": "Why this status"}),
           ("reason_class", {"uk": "Причина", "en": "Reason class"}),
           ("missing", {"uk": "Чого бракує", "en": "What is missing"}),
           ("result", {"uk": "Результат тесту", "en": "Test result"}),
           ("sources", {"uk": "Джерело", "en": "Source"}), ("decided_by", {"uk": "Хто вирішив", "en": "Decided by"}),
           ("decided", {"uk": "Дата рішення", "en": "Decided on"}),
           ("revisit", {"uk": "Повернутись", "en": "Come back on"}))
TAKEN_TEXT = ("title", "area", "missing", "evidence")     # a place's text edits that come back into the bank
HIDDEN = re.compile(r"\[contact hidden\]|\[hidden: ")       # what `clean` leaves where it hid something
PAGE_WORDS = {
    "uk": {"statement": "Гіпотеза", "if": "Якщо", "then": "то", "because": "бо", "sources": "Звідки",
           "evidence": "Доказ", "ice": "Оцінка ICE", "of": "з", "missing": "Чого бракує для рішення",
           "research": "Дослідження", "decision": "Рішення", "status": "Статус", "by": "Хто вирішив",
           "on": "Коли", "why": "Чому", "revisit": "Повернутись", "next": "Що далі", "epic": "Епік",
           "tasks": "Задачі", "feature_page": "Сторінка фічі", "flag": "Прапор", "experiment": "Експеримент",
           "result": "Результат тесту", "duplicate_of": "Дубль гіпотези", "decision_ref": "Запис рішення",
           "none": "ще немає", "log": "Історія", "running": "триває", "done": "завершено", "dropped": "зупинено"},
    "en": {"statement": "Hypothesis", "if": "If", "then": "then", "because": "because", "sources": "Where from",
           "evidence": "Evidence", "ice": "ICE score", "of": "of", "missing": "What is missing for a decision",
           "research": "Research", "decision": "Decision", "status": "Status", "by": "Decided by", "on": "When",
           "why": "Why", "revisit": "Come back on", "next": "What came next", "epic": "Epic", "tasks": "Tasks",
           "feature_page": "Feature page", "flag": "Flag", "experiment": "Experiment", "result": "Test result",
           "duplicate_of": "Duplicate of", "decision_ref": "Decision record", "none": "none yet", "log": "History",
           "running": "running", "done": "done", "dropped": "dropped"},
}


class Bad(Exception):
    pass


def result(**kw):
    print("BANK_RESULT " + json.dumps(kw, ensure_ascii=False))


# ------------------------------------------------------------------ input
def read_json(path, what):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except OSError as e:
        raise Bad("%s does not read: %s" % (what, e.strerror or type(e).__name__))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise Bad("%s is not JSON" % what)


def text(v, limit=2000):
    """One line of read text: a string or a number, white space as one space, cut at `limit`."""
    if v is None or isinstance(v, (dict, list, bool)):
        return ""
    return re.sub(r"\s+", " ", str(v)).strip()[:limit]


def clean(v, limit=2000):
    """Read text fit for a team's page or place: one line, a person's e-mail or phone hidden, a string that holds a
    secret hidden whole. Links stay — a source is usually one."""
    v = nt.CONTACT.sub("[contact hidden]", text(v, limit))
    kinds = cn.scan(v)
    return "[hidden: %s]" % ", ".join(kinds) if kinds else v


def day(v):
    v = text(v, 10)
    if not DAY.match(v):
        return ""
    try:
        datetime.date.fromisoformat(v)
    except ValueError:
        return ""
    return v


def today_of(a):
    if a.today:
        if not day(a.today):
            raise Bad("--today is not a day (YYYY-MM-DD)")
        return a.today
    return datetime.date.today().isoformat()


def days_between(a, b):
    return (datetime.date.fromisoformat(b) - datetime.date.fromisoformat(a)).days


def rows_of(data, what):
    """A list of objects, bare or under `rows` / `decisions` / `links` / `tasks`."""
    if isinstance(data, dict):
        for k in ("rows", "decisions", "links", "tasks"):
            if isinstance(data.get(k), list):
                data = data[k]
                break
    if not isinstance(data, list) or any(not isinstance(r, dict) for r in data):
        raise Bad("%s is not a list of objects" % what)
    return data


# ------------------------------------------------------------------ the bank file
def new_bank(product, prefix):
    if not PREFIX.match(prefix or ""):
        raise Bad("--prefix is one to four letters")
    return {"schema": SCHEMA, "product": text(product, 80), "prefix": prefix, "next": 1, "hypotheses": []}


def load_bank(path, create=None):
    """The bank; with `create` = (product, prefix) a file that is not there yet is a new, empty bank."""
    if not os.path.exists(path):
        if create:
            return new_bank(*create)
        raise Bad("the bank does not read: no such file")
    bank = read_json(path, "the bank")
    if not isinstance(bank, dict) or bank.get("schema") != SCHEMA:
        raise Bad("the bank is not %s" % SCHEMA)
    hs = bank.get("hypotheses")
    if not isinstance(hs, list) or any(not isinstance(h, dict) or not text(h.get("id")) for h in hs):
        raise Bad("the bank's hypotheses do not read")
    if not PREFIX.match(str(bank.get("prefix") or "")) or not isinstance(bank.get("next"), int):
        raise Bad("the bank's prefix or counter does not read")
    seen = set()
    for h in hs:
        if h["id"] in seen or h.get("status") not in STATUSES:
            raise Bad("the bank's record %s does not read" % text(h["id"], 20))
        seen.add(h["id"])
        for k in ("tasks", "sources", "research", "history", "incomplete"):
            if not isinstance(h.get(k, []), list):
                raise Bad("the bank's record %s does not read" % text(h["id"], 20))
            h.setdefault(k, [])
    return bank


def save_bank(path, bank):
    """Replace the bank atomically where it lives; the version before it stays beside it as `<file>.prev`."""
    real = os.path.realpath(path)
    folder = os.path.dirname(real) or "."
    try:
        os.makedirs(folder, exist_ok=True)
        if os.path.exists(real):
            with open(real, "rb") as src, open(real + ".prev", "wb") as dst:
                dst.write(src.read())
        fd, tmp = tempfile.mkstemp(prefix=".bank-", dir=folder)
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:
                json.dump(bank, f, ensure_ascii=False, indent=1)
                f.write("\n")
            os.replace(tmp, real)
        except BaseException:
            if os.path.exists(tmp):
                os.remove(tmp)
            raise
    except OSError as e:
        print("hypothesis_bank: the bank cannot be written: %s" % (e.strerror or type(e).__name__), file=sys.stderr)
        raise SystemExit(1)


def by_id(bank):
    return {h["id"]: h for h in bank["hypotheses"]}


def log(h, date, to, by, note=""):
    entry = {"date": date, "from": h.get("status", ""), "to": to, "by": by}
    if note:
        entry["note"] = note
    h.setdefault("history", []).append(entry)


def brief(h):
    out = {"id": h["id"], "title": h.get("title", ""), "status": h["status"]}
    for k in ("reason", "reason_class", "revisit", "decided"):
        if h.get(k):
            out[k] = h[k]
    return out


# ------------------------------------------------------------------ names
def core(s):
    return re.sub(r"[^\w\s]+", " ", cs.norm(s)).strip()


def same_title(a, b):
    a, b = " ".join(core(a).split()), " ".join(core(b).split())
    return bool(a) and a == b


def similar(a, b):
    """Two titles where one holds the other as whole words, or most words in common — a doubt to ask about."""
    a, b = " ".join(core(a).split()), " ".join(core(b).split())
    if not a or not b or a == b:
        return False
    short, long_ = (a, b) if len(a) <= len(b) else (b, a)
    if len(short) >= MIN_SIMILAR and re.search(r"(?<!\w)%s(?!\w)" % re.escape(short), long_):
        return True
    wa, wb = set(WORD.findall(a)), set(WORD.findall(b))
    if len(wa) < 3 or len(wb) < 3:
        return False
    return len(wa & wb) / len(wa | wb) >= JACCARD


# ------------------------------------------------------------------ ICE
def ice_of(value, scale):
    """(value, scale, error) — a number within its scale; the scale guessed from the value when it is not given."""
    if value is None or value == "":
        return None, None, False
    try:
        v = float(str(value).replace(",", "."))
    except ValueError:
        return None, None, True
    if scale in (None, ""):
        s = next((x for x in SCALES if v <= x), None)
    else:
        try:
            s = int(float(str(scale)))
        except ValueError:
            return None, None, True
    if s not in SCALES or v < 0 or v > s:
        return None, None, True
    return (int(v) if v == int(v) else round(v, 2)), s, False


def ratio(h):
    if h.get("ice") is None or not h.get("ice_scale"):
        return -1.0
    return float(h["ice"]) / float(h["ice_scale"])


# ------------------------------------------------------------------ decisions (decide, take, add's legacy rows)
def decision_of(raw, today):
    """A decision as the bank keeps it, from a row of read text."""
    return {"id": text(raw.get("id"), 20), "to": text(raw.get("to") or raw.get("status"), 20),
            "reason": text(raw.get("reason")), "reason_class": text(raw.get("reason_class"), 20),
            "revisit": text(raw.get("revisit"), 10), "by": text(raw.get("by") or raw.get("decided_by"), 120),
            "date": day(raw.get("date") or raw.get("decided")) or today, "note": text(raw.get("note")),
            "duplicate_of": text(raw.get("duplicate_of"), 20),
            "decision_ref": text(raw.get("decision_ref"), 2000) if URL.match(text(raw.get("decision_ref"), 2000)) else ""}


def decision_errors(d, h, ids):
    """(blocking findings, notes) of one decision on the record `h` (None for a row not in the bank yet)."""
    block, note = [], []
    if d["to"] not in HUMAN + ("to_decide",):
        return [("bad_status", d["to"] or "(none)")], note
    if not d["by"]:
        block.append(("no_owner", ""))
    if d["to"] == "rejected":
        if not d["reason"] or d["reason_class"] not in REASONS:
            block.append(("no_reason", d["reason_class"] or "(no reason class)"))
        elif d["reason_class"] == "duplicate" and (d["duplicate_of"] not in ids or
                                                   (h is not None and d["duplicate_of"] == h["id"])):
            block.append(("bad_duplicate", d["duplicate_of"] or "(none)"))
        elif d["reason_class"] == "test" and h is not None and not h.get("result"):
            note.append(("no_result", ""))
    elif d["to"] == "deferred":
        if not d["reason"]:
            block.append(("no_reason", ""))
        if not day(d["revisit"]) or d["revisit"] <= d["date"]:
            block.append(("no_revisit", d["revisit"] or "(none)"))
    elif d["to"] == "to_decide":
        if h is not None and h["status"] in ("deferred", "rejected") and not d["reason"]:
            block.append(("no_reason", ""))
    if h is not None:
        if d["to"] in ("deferred", "rejected") and h["status"] in ("planned", "in_progress") and h.get("tasks"):
            note.append(("open_tasks", ", ".join(h["tasks"])))
        if d["to"] == "taken" and h.get("incomplete"):
            note.append(("incomplete", ", ".join(h["incomplete"])))
    return block, note


def apply_decision(h, d):
    log(h, d["date"], d["to"], d["by"], d["reason"] or d["note"])
    h["status"] = d["to"]
    h["decided_by"], h["decided"] = d["by"], d["date"]
    h["reason"] = d["reason"] or d["note"]
    h["reason_class"] = d["reason_class"] if d["to"] == "rejected" else ""
    h["revisit"] = d["revisit"] if d["to"] == "deferred" else ""
    h["duplicate_of"] = d["duplicate_of"] if d["to"] == "rejected" and d["reason_class"] == "duplicate" else ""
    if d["decision_ref"]:
        h["decision_ref"] = d["decision_ref"]


def plan_decisions(bank, raws, today):
    """(decisions to apply, findings) — a decision with a blocking finding is not applied."""
    ids = by_id(bank)
    apply_, findings, seen = [], [], set()
    for raw in raws:
        d = decision_of(raw, today)
        h = ids.get(d["id"])
        if h is None:
            findings.append({"id": d["id"], "finding": "unknown_id"})
            continue
        if d["id"] in seen:
            findings.append({"id": d["id"], "finding": "twice"})
            continue
        seen.add(d["id"])
        if d["to"] == h["status"]:
            findings.append({"id": d["id"], "finding": "no_change"})
            continue
        block, note = decision_errors(d, h, ids)
        for name, detail in block + note:
            findings.append({"id": d["id"], "finding": name, "detail": detail, "blocks": (name, detail) in block})
        if not block:
            apply_.append(d)
    return apply_, findings


# ------------------------------------------------------------------ add
def cmd_add(a):
    today = today_of(a)
    bank = load_bank(a.bank, create=(a.product, a.prefix) if a.product else None)
    data = read_json(a.rows, "the rows")
    file_source = text(data.get("source"), 400) if isinstance(data, dict) else ""
    raws = rows_of(data, "the rows")
    answers = read_json(a.answers, "the answers") if a.answers else {}
    if not isinstance(answers, dict):
        raise Bad("the answers are not an object")
    ids = by_id(bank)
    out, findings, batch, used = [], [], [], set()
    for i, raw in enumerate(raws):
        rid = text(raw.get("row"), 20) or "r%d" % (i + 1)
        row = {"row": rid, "title": text(raw.get("title"), 400)}
        source = text(raw.get("source"), 400) or file_source
        because = text(raw.get("because"))
        refuse = []
        if not row["title"]:
            refuse.append("no_title")
        if not source:
            refuse.append("no_source")
        if not because and not a.legacy:
            refuse.append("no_because")
        if refuse:
            row["verdict"] = "refused"
            row["why"] = refuse
            findings += [{"row": rid, "finding": f} for f in refuse]
            out.append(row)
            continue
        if any(same_title(row["title"], t) for t in batch):
            row["verdict"] = "twice"
            out.append(row)
            continue
        batch.append(row["title"])
        same = [h for h in bank["hypotheses"] if same_title(row["title"], h.get("title"))]
        near = [h for h in bank["hypotheses"] if similar(row["title"], h.get("title"))]
        answer = answers.get(rid)
        if same:
            row["verdict"], row["matches"] = "exists", [brief(same[0])]
        elif near and answer is None:
            row["verdict"], row["matches"] = "ask", [brief(h) for h in near[:5]]
        elif near and answer == "new":
            row["verdict"] = "new"
        elif near and answer in [h["id"] for h in near]:
            row["verdict"], row["matches"] = "exists", [brief(ids[answer])]
        elif near:
            row["verdict"], row["matches"] = "ask", [brief(h) for h in near[:5]]
            findings.append({"row": rid, "finding": "bad_answer", "detail": text(answer, 40)})
        else:
            row["verdict"] = "new"
        if answer is not None:
            used.add(rid)
        row["_raw"], row["_source"], row["_because"] = raw, source, because
        out.append(row)
    for rid in answers:
        if rid not in used:
            findings.append({"row": text(rid, 20), "finding": "bad_answer", "detail": "not asked"})

    created, merged, nxt = [], [], bank["next"]
    for row in out:
        raw, source, because = row.pop("_raw", None), row.pop("_source", ""), row.pop("_because", "")
        if row["verdict"] == "exists":
            h = ids[row["matches"][0]["id"]]
            if source not in h["sources"] and {"id": h["id"], "source": source} not in merged:
                merged.append({"id": h["id"], "source": source})
                if a.write:
                    h["sources"].append(source)
        elif row["verdict"] == "new":
            hid = "%s-%03d" % (bank["prefix"], nxt)
            nxt += 1
            value, scale, bad = ice_of(raw.get("ice"), raw.get("ice_scale"))
            if bad:
                findings.append({"row": row["row"], "finding": "bad_ice", "detail": text(raw.get("ice"), 20)})
            h = {"id": hid, "title": row["title"], "if": text(raw.get("if")), "then": text(raw.get("then")),
                 "because": because, "status": "to_decide", "area": text(raw.get("area"), 120), "ice": value,
                 "ice_scale": scale, "evidence": text(raw.get("evidence")), "sources": [source],
                 "missing": text(raw.get("missing")), "epic": "", "tasks": [], "page": "", "feature_page": "",
                 "flag": "", "experiment": "", "research": [], "result": "", "reason": "", "reason_class": "",
                 "revisit": "", "decided_by": "", "decided": "", "duplicate_of": "", "decision_ref": "",
                 "incomplete": [k for k, v in (("if", raw.get("if")), ("then", raw.get("then")), ("because", because))
                                if not text(v)],
                 "added": today, "history": [{"date": today, "from": "", "to": "to_decide", "by": "intake"}]}
            epic = text(raw.get("epic"), 30)
            if epic and ISSUE_KEY.match(epic):
                h["epic"] = epic
            elif epic:
                findings.append({"row": row["row"], "finding": "bad_key", "detail": epic})
            for key in raw.get("tasks") if isinstance(raw.get("tasks"), list) else []:
                key = text(key, 30)
                if ISSUE_KEY.match(key):
                    if key not in h["tasks"]:
                        h["tasks"].append(key)
                else:
                    findings.append({"row": row["row"], "finding": "bad_key", "detail": key})
            legacy = text(raw.get("status"), 20) if a.legacy else ""
            if legacy in DERIVED:                       # an old list's own word for work already under way or out
                log(h, today, legacy, "legacy")
                h["status"] = legacy
            elif legacy and legacy != "to_decide":
                d = decision_of(dict(raw, id=hid), today)
                block, _ = decision_errors(d, None, set(ids) | {c["id"] for c in created})
                if block:
                    findings.append({"row": row["row"], "finding": "bad_decision",
                                     "detail": ", ".join(n for n, _ in block)})
                else:
                    apply_decision(h, d)
            row["id"] = hid
            created.append(h)
    if a.write:
        bank["hypotheses"] += created
        bank["next"] = nxt
        if created or merged:
            save_bank(a.bank, bank)
    counts = {v: sum(1 for r in out if r["verdict"] == v) for v in VERDICTS}
    res = "ask" if counts["ask"] else ("found" if counts["exists"] or counts["refused"] or counts["twice"] else "clear")
    result(cmd="add", result=res, rows=out, counts=counts, create=[h["id"] for h in created], merge=merged,
           findings=findings, written=bool(a.write and (created or merged)), total=len(bank["hypotheses"]))


# ------------------------------------------------------------------ decide
def cmd_decide(a):
    today = today_of(a)
    bank = load_bank(a.bank)
    apply_, findings = plan_decisions(bank, rows_of(read_json(a.decisions, "the decisions"), "the decisions"), today)
    ids = by_id(bank)
    plan = [{"id": d["id"], "from": ids[d["id"]]["status"], "to": d["to"]} for d in apply_]
    if a.write and apply_:
        for d in apply_:
            apply_decision(ids[d["id"]], d)
        save_bank(a.bank, bank)
    blocked = sorted({f["id"] for f in findings if f.get("blocks") or f["finding"] in ("unknown_id", "twice")})
    result(cmd="decide", result="nothing" if not plan else ("partial" if blocked else "clear"), apply=plan,
           blocked=blocked, findings=findings, written=bool(a.write and apply_))


# ------------------------------------------------------------------ link
LINK_TEXT = {"missing": 2000, "result": 600, "flag": 120, "experiment": 120, "area": 120, "evidence": 2000}
LINK_URL = ("page", "feature_page", "decision_ref")


def cmd_link(a):
    today = today_of(a)
    bank = load_bank(a.bank)
    ids = by_id(bank)
    changes, findings = [], []
    known = {"id", "epic", "tasks", "tasks_remove", "research"} | set(LINK_TEXT) | set(LINK_URL)
    for raw in rows_of(read_json(a.links, "the links"), "the links"):
        hid = text(raw.get("id"), 20)
        h = ids.get(hid)
        if h is None:
            findings.append({"id": hid, "finding": "unknown_id"})
            continue
        new = {}
        for k in raw:
            if k not in known:
                findings.append({"id": hid, "finding": "unknown_field", "detail": text(k, 40)})
        if "epic" in raw:
            epic = text(raw["epic"], 30)
            if epic and not ISSUE_KEY.match(epic):
                findings.append({"id": hid, "finding": "bad_key", "detail": epic})
            elif epic != h.get("epic", ""):
                new["epic"] = epic
        tasks = list(h["tasks"])
        for key in raw.get("tasks") if isinstance(raw.get("tasks"), list) else []:
            key = text(key, 30)
            if not ISSUE_KEY.match(key):
                findings.append({"id": hid, "finding": "bad_key", "detail": key})
            elif key not in tasks:
                tasks.append(key)
        for key in raw.get("tasks_remove") if isinstance(raw.get("tasks_remove"), list) else []:
            if text(key, 30) in tasks:
                tasks.remove(text(key, 30))
        if tasks != h["tasks"]:
            new["tasks"] = tasks
        for k in LINK_URL:
            if k in raw:
                v = text(raw[k], 2000)
                if v and not URL.match(v):
                    findings.append({"id": hid, "finding": "bad_link", "detail": k})
                elif v != h.get(k, ""):
                    new[k] = v
        for k, limit in LINK_TEXT.items():
            if k in raw and text(raw[k], limit) != h.get(k, ""):
                new[k] = text(raw[k], limit)
        if isinstance(raw.get("research"), dict):
            r = raw["research"]
            ref = text(r.get("ref"), 400)
            item = {"ref": ref, "kind": text(r.get("kind"), 20), "state": text(r.get("state"), 20) or "running",
                    "started": day(r.get("started")) or today, "finding": text(r.get("finding"), 600)}
            old = next((x for x in h["research"] if x.get("ref") == ref), None)
            if old:
                item["kind"] = item["kind"] or old.get("kind", "")
                item["started"] = day(r.get("started")) or old.get("started", today)
            if not ref or item["kind"] not in RESEARCH_KINDS or item["state"] not in RESEARCH_STATES:
                findings.append({"id": hid, "finding": "bad_research", "detail": ref or "(no ref)"})
            else:
                if item["state"] != "running":
                    item["ended"] = day(r.get("ended")) or today
                research = [x for x in h["research"] if x.get("ref") != ref] + [item]
                if old != item:
                    new["research"] = research
        elif "research" in raw:
            findings.append({"id": hid, "finding": "bad_research", "detail": "(not an object)"})
        if new:
            changes.append({"id": hid, "fields": sorted(new)})
            if a.write:
                h.update(new)
    if a.write and changes:
        save_bank(a.bank, bank)
    result(cmd="link", result="nothing" if not changes else ("partial" if findings else "clear"), changes=changes,
           findings=findings, written=bool(a.write and changes))


# ------------------------------------------------------------------ sync
def derive(states):
    """The derived status of a hypothesis from its live tasks' categories."""
    if all(s == "done" for s in states):
        return "shipped"
    if all(s == "todo" for s in states):
        return "planned"
    return "in_progress"


def cmd_sync(a):
    today = today_of(a)
    bank = load_bank(a.bank)
    state = {}
    for t in rows_of(read_json(a.state, "the state"), "the state"):
        key = text(t.get("key"), 30)
        cat = CATEGORY.get(text(t.get("status_category"), 30).casefold())
        if not ISSUE_KEY.match(key) or (cat is None and not t.get("gone")):
            raise Bad("the state's task %s does not read" % (key or "(no key)"))
        state[key] = "gone" if t.get("gone") else ("dropped" if t.get("dropped") else cat)
    changes, findings = [], []
    for h in bank["hypotheses"]:
        hid, was = h["id"], h["status"]
        if not h["tasks"]:
            if was in ("planned", "in_progress"):
                findings.append({"id": hid, "finding": "no_tasks"})
            continue
        unread = [k for k in h["tasks"] if k not in state]
        if unread:
            findings.append({"id": hid, "finding": "task_unread", "detail": ", ".join(unread)})
            continue
        live = [state[k] for k in h["tasks"] if state[k] not in ("gone", "dropped")]
        if not live:
            findings.append({"id": hid, "finding": "tasks_dropped", "detail": ", ".join(h["tasks"])})
            continue
        to = derive(live)
        if was in ("deferred", "rejected"):
            if to != "planned":
                findings.append({"id": hid, "finding": "status_conflict", "detail": to})
            continue
        if to == was:
            continue
        if was == "to_decide":
            findings.append({"id": hid, "finding": "decided_by_task", "detail": ", ".join(h["tasks"])})
        if to == "shipped" and (h.get("flag") or h.get("experiment")) and not h.get("result"):
            findings.append({"id": hid, "finding": "no_result"})
        changes.append({"id": hid, "from": was, "to": to, "why": "%d of %d tasks done" % (
            sum(1 for s in live if s == "done"), len(live))})
    if a.write and changes:
        ids = by_id(bank)
        for c in changes:
            log(ids[c["id"]], today, c["to"], "sync", c["why"])
            ids[c["id"]]["status"] = c["to"]
        save_bank(a.bank, bank)
    result(cmd="sync", result="nothing" if not changes else "clear", changes=changes, findings=findings,
           written=bool(a.write and changes), read=len(state))


# ------------------------------------------------------------------ a place
def labels_to_ids(table):
    out = {}
    for lang in table.values():
        for key, label in lang.items():
            out[cs.norm(label)] = key
    for key in next(iter(table.values())):
        out[cs.norm(key)] = key
    return out


def column_map(bank):
    """A place's column name (normalised) → the bank's field: every language's default, then the bank's own names."""
    out = {}
    for field, names in COLUMNS:
        out[cs.norm(field)] = field
        for label in names.values():
            out[cs.norm(label)] = field
    own = (bank.get("place") or {}).get("columns") if isinstance(bank.get("place"), dict) else None
    for label, field in (own or {}).items() if isinstance(own, dict) else []:
        if field in dict(COLUMNS):
            out[cs.norm(label)] = field
    return out


def cmd_place_set(a):
    bank = load_bank(a.bank)
    raw = read_json(a.place, "the place")
    if not isinstance(raw, dict):
        raise Bad("the place is not an object")
    place, findings = {}, []
    kind = text(raw.get("kind"), 40)
    if kind not in PLACE_KINDS:
        raise Bad("the place's kind is not one of %s" % ", ".join(PLACE_KINDS))
    place["kind"] = kind
    for k in ("ref", "pages_folder"):
        v = text(raw.get(k), 2000)
        if v and not URL.match(v):
            findings.append({"finding": "bad_link", "detail": k})
        elif v:
            place[k] = v
    fields = dict(COLUMNS)
    columns = raw.get("columns") if isinstance(raw.get("columns"), dict) else {}
    for label, field in columns.items():
        if field in fields and text(label, 80):
            place.setdefault("columns", {})[text(label, 80)] = field
        else:
            findings.append({"finding": "unknown_field", "detail": text(field, 40)})
    changed = place != (bank.get("place") or {})
    if a.write and changed:
        bank["place"] = place
        save_bank(a.bank, bank)
    result(cmd="place-set", result="nothing" if not changed else ("partial" if findings else "clear"), place=place,
           findings=findings, written=bool(a.write and changed))


def cmd_place_rows(a):
    bank = load_bank(a.bank)
    try:
        with open(a.csv, encoding="utf-8-sig", newline="") as f:
            raw = f.read()
    except (OSError, UnicodeDecodeError):
        raise Bad("the place's CSV does not read")
    # a database reads as three blocks — fields, views, entries — split by an empty line; the entries start `_id,`
    m = re.search(r"(?:\A|\r?\n\r?\n)(_id,.*)\Z", raw, re.S)
    block = m.group(1) if m else raw
    table = list(csv.reader(io.StringIO(block)))
    table = [r for r in table if any(c.strip() for c in r)]
    if len(table) < 1:
        raise Bad("the place's CSV has no rows")
    cmap = column_map(bank)
    header = [cmap.get(cs.norm(c)) if c != "_id" else "_index" for c in table[0]]
    if "id" not in header or "status" not in header:
        raise Bad("the place's CSV has no id or status column the bank knows")
    rows, unmapped = [], [c for c, f in zip(table[0], header) if f is None]
    for line in table[1:]:
        row = {f: (line[i].strip() if i < len(line) else "") for i, f in enumerate(header) if f}
        if "tasks" in row:
            row["tasks"] = [k for k in re.split(r"[|,;\s]+", row["tasks"]) if k]
        rows.append(row)
    out = {"rows": rows, "columns": [c for c in table[0] if c != "_id"]}
    if a.out:
        try:
            with open(a.out, "w", encoding="utf-8") as f:
                json.dump(out, f, ensure_ascii=False, indent=1)
        except OSError:
            raise Bad("--out cannot be written")
    result(cmd="place-rows", result="clear", count=len(rows), unmapped=unmapped, out=a.out or "",
           rows=[] if a.out else rows)


def cmd_take(a):
    today = today_of(a)
    bank = load_bank(a.bank)
    ids = by_id(bank)
    status_ids, reason_ids = labels_to_ids(STATUS_LABEL), labels_to_ids(REASON_LABEL)
    raws, edits, findings, seen = [], [], [], set()
    for row in rows_of(read_json(a.place, "the place"), "the place"):
        hid = text(row.get("id"), 20)
        h = ids.get(hid)
        if h is None:
            findings.append({"id": hid, "finding": "new_in_place", "detail": text(row.get("title"), 200)})
            continue
        if hid in seen:
            findings.append({"id": hid, "finding": "twice"})
            continue
        seen.add(hid)
        for k in TAKEN_TEXT:
            if k not in row or cs.norm(row[k]) in (cs.norm(h.get(k, "")), cs.norm(clean(h.get(k, "")))):
                continue
            new = text(row[k], 2000 if k != "title" else 400)
            if not new and (k == "title" or not h.get(k)):      # a title is never emptied; empty stays empty
                continue
            if clean(h.get(k, "")) != text(h.get(k, "")) and HIDDEN.search(new):
                findings.append({"id": hid, "finding": "hidden_text", "detail": k})     # the place shows less than the bank holds
                continue
            edits.append({"id": hid, "field": k, "from": h.get(k, ""), "to": new})
        label = text(row.get("status"), 40)
        to = status_ids.get(cs.norm(label))
        if to is None:
            if label:
                findings.append({"id": hid, "finding": "bad_status", "detail": label})
            continue
        if to == h["status"]:
            continue
        if to in DERIVED:
            findings.append({"id": hid, "finding": "derived_edited", "detail": label})
            continue
        rc = text(row.get("reason_class"), 40)
        raws.append({"id": hid, "to": to, "reason": row.get("reason"), "reason_class": reason_ids.get(cs.norm(rc), rc),
                     "revisit": row.get("revisit"), "by": row.get("decided_by") or row.get("by"),
                     "date": row.get("decided"), "duplicate_of": row.get("duplicate_of")})
    missing = [h["id"] for h in bank["hypotheses"] if h["id"] not in seen]
    if missing:
        findings.append({"finding": "missing_in_place", "detail": "%d" % len(missing), "ids": missing[:50]})
    apply_, more = plan_decisions(bank, raws, today)
    findings += more
    plan = [{"id": d["id"], "from": ids[d["id"]]["status"], "to": d["to"]} for d in apply_]
    if a.write and (apply_ or edits):
        for d in apply_:
            apply_decision(ids[d["id"]], d)
        for e in edits:
            ids[e["id"]][e["field"]] = e["to"]
        save_bank(a.bank, bank)
    ask = sorted({f["id"] for f in more if f.get("blocks")})
    result(cmd="take", result="ask" if ask else ("nothing" if not plan and not edits else "clear"), decisions=plan,
           edits=edits, ask=ask, findings=findings, written=bool(a.write and (apply_ or edits)))


def cell(h, field, lang):
    v = h.get(field)
    if field == "status":
        return STATUS_LABEL[lang][h["status"]]
    if field == "reason_class":
        return REASON_LABEL[lang].get(v or "", "")
    if field == "tasks":
        return ", ".join(v or [])
    if field == "sources":
        return "; ".join(clean(x, 400) for x in v or [])
    if field in ("ice", "ice_scale"):
        return "" if v is None else str(v)
    return clean(v)


def cmd_rows(a):
    bank = load_bank(a.bank)
    lang = a.lang
    hs = bank["hypotheses"]
    if a.status:
        want = [s for s in a.status.split(",") if s]
        if any(s not in STATUSES for s in want):
            raise Bad("--status names a status the bank does not have")
        hs = [h for h in hs if h["status"] in want]
    header = [names[lang] for _, names in COLUMNS]
    fields = [f for f, _ in COLUMNS]
    rows = [[cell(h, f, lang) for f in fields] for h in hs]
    ops = None
    if a.current:
        cur = rows_of(read_json(a.current, "the place's rows"), "the place's rows")
        at = {text(r.get("id"), 20): r for r in cur if text(r.get("id"), 20)}
        ops = {"add": [], "edit": [], "foreign": []}
        known = by_id(bank)
        for h, row in zip(hs, rows):
            r = at.get(h["id"])
            if r is None:
                ops["add"].append(dict(zip(header, row)))
                continue
            diff = {}
            for f, label, value in zip(fields, header, row):
                if f not in r:
                    continue
                old = ", ".join(r[f]) if isinstance(r[f], list) else text(r[f])
                if cs.norm(old) != cs.norm(value):
                    diff[label] = value
            if diff:
                ops["edit"].append({"id": h["id"], "index": r.get("_index", ""), "cells": diff})
        ops["foreign"] = [text(r.get("id"), 20) or text(r.get("title"), 120) for r in cur
                          if text(r.get("id"), 20) not in known]
    if a.format == "md":
        body = "\n".join([nt.row_line(header), nt.row_line(["---"] * len(header))] +
                         [nt.row_line(r) for r in rows]) + "\n"
    elif a.format == "csv":
        buf = io.StringIO()
        w = csv.writer(buf, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)
        body = buf.getvalue()
    else:
        body = json.dumps({"header": header, "rows": rows, "ops": ops}, ensure_ascii=False, indent=1) + "\n"
    try:
        with open(a.out, "w", encoding="utf-8", newline="") as f:
            f.write(body)
    except OSError:
        raise Bad("--out cannot be written")
    counts = {k: len(v) for k, v in ops.items()} if ops else {}
    result(cmd="rows", result="clear", count=len(rows), out=a.out, format=a.format, ops=counts,
           findings=[{"finding": "foreign_row", "detail": x} for x in (ops or {}).get("foreign", [])])


# ------------------------------------------------------------------ queue, stale, summary
def cmd_queue(a):
    bank = load_bank(a.bank)
    hs = [h for h in bank["hypotheses"] if h["status"] == "to_decide" and not h["tasks"]]
    if a.area_file:
        try:
            with open(a.area_file, encoding="utf-8") as f:
                want = cs.norm(f.read())
        except (OSError, UnicodeDecodeError):
            raise Bad("--area-file does not read")
        hs = [h for h in hs if cs.norm(h.get("area")) == want]
    hs.sort(key=lambda h: (-ratio(h), h["id"]))
    top = hs[:max(1, a.n)]
    scales = {h["ice_scale"] for h in top if h.get("ice_scale")}
    items = [{"id": h["id"], "title": h["title"], "area": h.get("area", ""), "ice": h.get("ice"),
              "ice_scale": h.get("ice_scale"), "missing": h.get("missing", ""), "incomplete": h.get("incomplete", []),
              "research": [r["ref"] for r in h["research"] if r.get("state") == "running"]} for h in top]
    result(cmd="queue", result="clear" if items else "nothing", items=items, waiting=len(hs),
           mixed_scales=len(scales) > 1, no_ice=sum(1 for h in hs if h.get("ice") is None))


def last_move(h, today):
    dates = [e.get("date") for e in h.get("history", []) if day(e.get("date"))]
    return max(dates) if dates else (day(h.get("added")) or today)


def cmd_stale(a):
    today = today_of(a)
    bank = load_bank(a.bank)
    items = []
    for h in bank["hypotheses"]:
        base = {"id": h["id"], "title": h["title"]}
        if h["status"] == "deferred" and day(h.get("revisit")) and h["revisit"] <= today:
            items.append(dict(base, signal="revisit_due", days=days_between(h["revisit"], today)))
        if h["status"] == "taken" and not h["tasks"]:
            n = days_between(last_move(h, today), today)
            if n > a.taken_days:
                items.append(dict(base, signal="taken_no_task", days=n))
        for r in h["research"]:
            if r.get("state") == "running" and day(r.get("started")):
                n = days_between(r["started"], today)
                if n > a.research_days:
                    items.append(dict(base, signal="research_long", days=n, ref=r["ref"]))
        if h["status"] == "shipped" and (h.get("flag") or h.get("experiment")) and not h.get("result"):
            items.append(dict(base, signal="no_result", days=days_between(last_move(h, today), today)))
        if h["status"] == "to_decide" and not h["tasks"]:
            n = days_between(last_move(h, today), today)
            if n > a.undecided_days and ratio(h) >= a.undecided_ice:
                items.append(dict(base, signal="undecided", days=n))
    order = {s: i for i, s in enumerate(SIGNALS)}
    items.sort(key=lambda x: (order[x["signal"]], -x["days"], x["id"]))
    result(cmd="stale", result="found" if items else "clear", items=items,
           counts={s: sum(1 for x in items if x["signal"] == s) for s in SIGNALS})


def cmd_summary(a):
    bank = load_bank(a.bank)
    hs = bank["hypotheses"]
    counts = {s: sum(1 for h in hs if h["status"] == s) for s in STATUSES}
    areas = {}
    for h in hs:
        if h["status"] == "to_decide":
            areas[h.get("area") or ""] = areas.get(h.get("area") or "", 0) + 1
    changes = []
    if a.since:
        if not day(a.since):
            raise Bad("--since is not a day (YYYY-MM-DD)")
        for h in hs:
            for e in h.get("history", []):
                if day(e.get("date")) and e["date"] >= a.since:
                    changes.append({"id": h["id"], "title": h["title"], "date": e["date"], "from": e.get("from", ""),
                                    "to": e.get("to", ""), "by": e.get("by", "")})
        changes.sort(key=lambda c: (c["date"], c["id"]))
    keys = sorted({k for h in hs for k in h["tasks"]})
    result(cmd="summary", result="clear", product=bank.get("product", ""), total=len(hs), counts=counts,
           to_decide_by_area=areas, changes=changes, task_keys=keys,
           research_running=sum(1 for h in hs for r in h["research"] if r.get("state") == "running"),
           place=bank.get("place") or {})


# ------------------------------------------------------------------ page
def cmd_page(a):
    bank = load_bank(a.bank)
    h = by_id(bank).get(a.id)
    if h is None:
        raise Bad("--id names no hypothesis of the bank")
    w, lang = PAGE_WORDS[a.lang], a.lang
    s = clean
    out = ["## %s" % w["statement"], ""]
    if h.get("if") or h.get("then") or h.get("because"):
        out.append("**%s** %s, **%s** %s, **%s** %s." % (w["if"], s(h.get("if")) or "…", w["then"],
                                                        s(h.get("then")) or "…", w["because"],
                                                        s(h.get("because")) or "…"))
    else:
        out.append(s(h["title"]))
    out += ["", "## %s" % w["sources"], ""] + ["- %s" % s(x) for x in h["sources"]]
    if h.get("evidence"):
        out += ["", "## %s" % w["evidence"], "", s(h["evidence"])]
    if h.get("ice") is not None:
        out += ["", "**%s:** %s %s %s" % (w["ice"], h["ice"], w["of"], h["ice_scale"])]
    out += ["", "## %s" % w["missing"], "", s(h.get("missing")) or w["none"]]
    out += ["", "## %s" % w["research"], ""]
    out += ["- %s — %s%s" % (s(r.get("ref")), w.get(r.get("state", ""), r.get("state", "")),
                             (": " + s(r["finding"])) if r.get("finding") else "") for r in h["research"]] \
        or [w["none"]]
    out += ["", "## %s" % w["decision"], "", "- **%s:** %s" % (w["status"], STATUS_LABEL[lang][h["status"]])]
    if h.get("decided_by"):
        out += ["- **%s:** %s" % (w["by"], s(h["decided_by"])), "- **%s:** %s" % (w["on"], h.get("decided", ""))]
    if h.get("reason"):
        cls = REASON_LABEL[lang].get(h.get("reason_class") or "", "")
        out.append("- **%s:** %s%s" % (w["why"], s(h["reason"]), (" (%s)" % cls) if cls else ""))
    for k in ("revisit", "duplicate_of", "decision_ref"):
        if h.get(k):
            out.append("- **%s:** %s" % (w[k], s(h[k])))
    nxt = [(k, ", ".join(h[k]) if k == "tasks" else s(h.get(k)))
           for k in ("epic", "tasks", "feature_page", "flag", "experiment", "result")]
    nxt = [(k, v) for k, v in nxt if v]
    if nxt:
        out += ["", "## %s" % w["next"], ""] + ["- **%s:** %s" % (w[k], v) for k, v in nxt]
    out += ["", "## %s" % w["log"], ""]
    out += ["- %s — %s%s" % (e.get("date", ""), STATUS_LABEL[lang].get(e.get("to"), e.get("to", "")),
                             (" (%s)" % s(e["by"])) if e.get("by") else "") for e in h.get("history", [])]
    body = "\n".join(out) + "\n"
    try:
        with open(a.out, "w", encoding="utf-8", newline="") as f:
            f.write(body)
    except OSError:
        raise Bad("--out cannot be written")
    result(cmd="page", result="clear", id=h["id"], title="%s - %s" % (h["id"], s(h["title"])), out=a.out,
           status=h["status"])


# ------------------------------------------------------------------ schema (validate-consistency.sh check 39)
def cmd_schema(a):
    result(cmd="schema", schema=SCHEMA, statuses=list(STATUSES), human=list(HUMAN), derived=list(DERIVED),
           reasons=list(REASONS), verdicts=list(VERDICTS), results=list(RESULTS), findings=list(FINDINGS),
           signals=list(SIGNALS), research_kinds=list(RESEARCH_KINDS), research_states=list(RESEARCH_STATES),
           fields=list(FIELDS), commands=list(COMMANDS), columns=[f for f, _ in COLUMNS],
           place_kinds=list(PLACE_KINDS))


CITES = ("skills/hypothesis-bank/SKILL.md", "skills/brainstorm-features/SKILL.md", "skills/cjm-research/SKILL.md",
         "skills/product-research/SKILL.md", "skills/feedback-triage/SKILL.md", "skills/experiment-tracker/SKILL.md",
         "skills/decision-log/SKILL.md", "references/persistent-storage.md")


def check_protocol(root):
    """Errors for validate-consistency.sh check 39 — the protocol, the script and the skills that run it agree."""
    errs, texts = [], {}
    for rel in ("references/hypothesis-bank-protocol.md",) + CITES:
        try:
            with open(os.path.join(root, rel), encoding="utf-8") as fh:
                texts[rel] = fh.read()
        except OSError:
            errs.append("%s is missing" % rel)
    proto = texts.get("references/hypothesis-bank-protocol.md")
    if proto is None:
        return errs
    for rel in CITES:
        if rel in texts and "hypothesis-bank" not in texts[rel]:
            errs.append("%s does not cite the hypothesis bank" % rel)
    skill = texts.get("skills/hypothesis-bank/SKILL.md", "")
    if skill and ("hypothesis_bank.py" not in skill or "hypothesis-bank-protocol.md" not in skill):
        errs.append("skills/hypothesis-bank/SKILL.md does not name the script and its protocol")
    for head, header, names, what in (
            ("2. The statuses", r"\| Status \| Who sets it \|", STATUSES, "STATUSES"),
            ("4. A decision", r"\| Reason class \| What \|", REASONS, "REASONS"),
            ("3. Intake", r"\| Verdict \| What \|", VERDICTS, "VERDICTS"),
            ("9. The script", r"\| Result \| What \|", RESULTS, "RESULTS"),
            ("9. The script", r"\| Finding \| What \|", FINDINGS, "FINDINGS"),
            ("6. Tracking", r"\| Signal \| What \|", SIGNALS, "SIGNALS"),
            ("5. A research", r"\| Kind \| What \|", RESEARCH_KINDS, "RESEARCH_KINDS"),
            ("7. The team's place", r"\| Place \| What \|", PLACE_KINDS, "PLACE_KINDS"),
            ("9. The script", r"\| Command \| What \|", COMMANDS, "COMMANDS")):
        sec = nt.section(proto, head)
        if what == "COMMANDS":
            rows = [nt.cmd_name(r[0]) for r in nt.table_after(sec, header)]
        else:
            rows = [nt.tick(r[0]) or "?" for r in nt.table_after(sec, header)]
        if rows != list(names):
            errs.append("hypothesis-bank-protocol.md §%s: %s ≠ hypothesis_bank.py %s %s" % (
                head.split(".")[0], "|".join(rows) or "(no table)", what, "|".join(names)))
    sec = nt.section(proto, "1. The record")
    rows = [nt.tick(r[0]) or "?" for r in nt.table_after(sec, r"\| Field \| What \|")]
    named = [f for cell_ in rows for f in cell_.split(", ")]
    if sorted(named) != sorted(FIELDS):
        errs.append("hypothesis-bank-protocol.md §1: the record's fields ≠ hypothesis_bank.py FIELDS (%s)" % ", ".join(
            sorted(set(named) ^ set(FIELDS))))
    return errs


def main(argv=None):
    ap = argparse.ArgumentParser(prog="hypothesis_bank.py", description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)

    def cmd(name, write=False, today=False):
        p = sub.add_parser(name)
        p.add_argument("--bank", required=True)
        if write:
            p.add_argument("--write", action="store_true")
        if today:
            p.add_argument("--today")
        return p

    p = cmd("add", write=True, today=True)
    p.add_argument("--rows", required=True)
    p.add_argument("--answers")
    p.add_argument("--legacy", action="store_true")
    p.add_argument("--product")
    p.add_argument("--prefix", default="H")
    p = cmd("decide", write=True, today=True)
    p.add_argument("--decisions", required=True)
    p = cmd("link", write=True, today=True)
    p.add_argument("--links", required=True)
    p = cmd("sync", write=True, today=True)
    p.add_argument("--state", required=True)
    p = cmd("place-set", write=True)
    p.add_argument("--place", required=True)
    p = cmd("place-rows")
    p.add_argument("--csv", required=True)
    p.add_argument("--out")
    p = cmd("take", write=True, today=True)
    p.add_argument("--place", required=True)
    p = cmd("rows")
    p.add_argument("--out", required=True)
    p.add_argument("--lang", choices=sorted(STATUS_LABEL), default="en")
    p.add_argument("--format", choices=("json", "md", "csv"), default="json")
    p.add_argument("--status")
    p.add_argument("--current")
    p = cmd("queue")
    p.add_argument("--n", type=int, default=7)
    p.add_argument("--area-file")
    p = cmd("stale", today=True)
    p.add_argument("--taken-days", type=int, default=DAYS["taken_no_task"])
    p.add_argument("--research-days", type=int, default=DAYS["research_long"])
    p.add_argument("--undecided-days", type=int, default=DAYS["undecided"])
    p.add_argument("--undecided-ice", type=float, default=0.2)
    p = cmd("summary")
    p.add_argument("--since")
    p = cmd("page")
    p.add_argument("--id", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--lang", choices=sorted(PAGE_WORDS), default="en")
    sub.add_parser("schema")
    try:
        a = ap.parse_args(argv)
    except SystemExit as e:
        raise SystemExit(2 if e.code else 0)
    try:
        {"add": cmd_add, "decide": cmd_decide, "link": cmd_link, "sync": cmd_sync, "place-set": cmd_place_set,
         "place-rows": cmd_place_rows,
         "take": cmd_take, "rows": cmd_rows, "queue": cmd_queue, "stale": cmd_stale, "summary": cmd_summary,
         "page": cmd_page, "schema": cmd_schema}[a.cmd](a)
    except Bad as e:
        print("hypothesis_bank: %s" % e, file=sys.stderr)
        raise SystemExit(2)
    except OSError as e:
        print("hypothesis_bank: a file does not read: %s" % (e.strerror or type(e).__name__), file=sys.stderr)
        raise SystemExit(2)


if __name__ == "__main__":
    main()
