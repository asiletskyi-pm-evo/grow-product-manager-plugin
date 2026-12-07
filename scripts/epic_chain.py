#!/usr/bin/env python3
"""epic_chain.py — the epic chain's planner: from what Jira and Confluence already hold to the writes, in order
(references/epic-chain-protocol.md, since v4.19.0).

  plan     the state of one epic (none, jira_only, page_only, unlinked, linked, ambiguous) and the writes that bring it
           to «an Epic in Jira and a page by the convention, linked both ways, labelled» — each write once, never a
           second Epic or a second page; the labels of the Epic as the whole list to send (Atlassian MCP v2 replaces it)
  record   the note's field `epic_chain` (epic_key, confluence_page_id, page_version, draft_sha, recorded) after the
           writes — every other byte of the note kept (publications.write_field, the code that writes `published`)
  schema   the states, operations, findings, fields and commands the protocol must agree with (check 33)

What was read from Jira and Confluence comes in a JSON state file (`--state`), never on the command line: a summary,
a title or a label is read text. The draft of the epic's page comes as a file (`--draft`); its fingerprint, not its
text, decides whether the page needs a new version. Every command ends with one `EPIC_RESULT {json}` line. Stdlib only
(Python 3.9). Exit 0; 2 for a wrong argument, a state or a note that does not read; 1 when the note cannot be written.
"""
import argparse, datetime, hashlib, json, os, re, sys, unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import note_table as nt  # noqa: E402  — reading a note, protocol tables
import publications as pub  # noqa: E402  — write_field

STATES = ("none", "jira_only", "page_only", "unlinked", "linked", "ambiguous")
OPS = ("create_epic", "edit_epic_labels", "create_page", "update_page", "add_page_labels", "link_issue_to_page")
FINDINGS = ("ambiguous_jira", "ambiguous_page", "recorded_gone", "not_epic", "name_drift", "page_edited",
            "off_convention", "other_project", "no_quarter", "bad_quarter", "no_goal", "bad_goal", "similar_name")
FIELDS = ("epic_key", "confluence_page_id", "page_version", "draft_sha", "recorded")
COMMANDS = ("plan", "record", "schema")
NEW_KEY = "$epic_key"                       # the key of the Epic this run creates, filled in after create_epic

PROJECT = re.compile(r"^[A-Z][A-Z0-9]{0,19}$")
ISSUE_KEY = re.compile(r"^([A-Z][A-Z0-9]{0,19})-(\d{1,9})$")
QUARTER = re.compile(r"^q[1-4]-\d{4}$")
PAGE_ID = re.compile(r"^\d{1,20}$")
SHA = re.compile(r"^[0-9a-f]{64}$")
# planning-core.md §2: `^(?:Epic - )?{PROJ}-(\d+)((?:\.\d+)*)\s*-\s*(.+)$`; an epic page has the prefix and no feature code
TITLE = re.compile(r"^Epic - ([A-Z][A-Z0-9]*)-(\d+)\s*-\s*(.+)$")
MAX_NAME = 200


class Bad(Exception):
    pass


def result(**kw):
    print("EPIC_RESULT " + json.dumps(kw, ensure_ascii=False))


def norm(s):
    """A name as compared: NFKC, case folded, dashes and quotes unified, runs of white space as one space."""
    s = unicodedata.normalize("NFKC", str(s or ""))
    s = re.sub(r"[‐-―−]", "-", s)
    s = re.sub(r"[‘’‚‛′`]", "'", s)
    s = re.sub(r"[“”„‟«»″]", '"', s)
    return re.sub(r"\s+", " ", s).strip().casefold()


TAG = re.compile(r"^(?:\[[^\[\]]{1,30}\]\s*)+")      # a team's tag before a summary: «[TEAM] …», «[TEAM+OPS] …»
MIN_SIMILAR = 6                                       # a shorter name is never «similar» by containment


def core(s):
    """A name as matched (since v4.26.1): norm() without a team's leading tags in brackets."""
    return TAG.sub("", norm(s)).strip()


def same_name(a, b):
    """One name: equal apart from a team's tag in brackets («[TEAM] Name» = «Name») and area segments before it
    («Area - Name» = «Name») — a summary, a page's title or the name in it against the epic's name."""
    a, b = core(a), core(b)
    if not a or not b:
        return False
    return a == b or a.endswith(" - " + b) or b.endswith(" - " + a)


page_name_is = same_name


def similar(a, b):
    """Two names where one holds the other as whole words — a doubt to ask about, never a match (since v4.26.1)."""
    a, b = core(a), core(b)
    short, long_ = (a, b) if len(a) <= len(b) else (b, a)
    if len(short) < MIN_SIMILAR or short == long_:
        return False
    return re.search(r"(?<!\w)%s(?!\w)" % re.escape(short), long_) is not None


def fingerprint(text):
    """sha256 of the draft as it would be written: LF line ends, trailing spaces and the blank edges dropped."""
    lines = [ln.rstrip() for ln in text.replace("\r\n", "\n").replace("\r", "\n").split("\n")]
    return hashlib.sha256("\n".join(lines).strip("\n").encode("utf-8")).hexdigest()


def title_for(key, name):
    return "Epic - %s - %s" % (key, name)


def parse_title(title):
    """(key, name) of a title by the convention, or None."""
    m = TITLE.match(str(title or "").strip())
    if not m:
        return None
    return "%s-%s" % (m.group(1), m.group(2)), m.group(3).strip()


# ------------------------------------------------------------------ inputs
def _str(v, what, limit=MAX_NAME, required=True):
    if v is None or v == "":
        if required:
            raise Bad("%s is missing" % what)
        return ""
    if not isinstance(v, str):
        raise Bad("%s is not text" % what)
    v = v.strip()
    if "\n" in v or "\r" in v or len(v) > limit:
        raise Bad("%s is not one line of at most %d characters" % (what, limit))
    return v


def _list(v, what):
    if v is None:
        return []
    if not isinstance(v, list):
        raise Bad("%s is not a list" % what)
    return v


def load_state(path):
    try:
        with open(path, encoding="utf-8") as f:
            st = json.load(f)
    except OSError as e:
        raise Bad("the state does not read: %s" % (e.strerror or type(e).__name__))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise Bad("the state is not JSON")
    if not isinstance(st, dict):
        raise Bad("the state is not a JSON object")
    project = _str(st.get("project"), "project", 20)
    if not PROJECT.match(project):
        raise Bad("project is not a Jira project key")
    out = {"project": project, "name": _str(st.get("name"), "name"),
           "quarter": _str(st.get("quarter"), "quarter", 20, required=False),
           "goal": _str(st.get("goal"), "goal", 40, required=False), "jira": [], "pages": [],
           "confirmed_new": st.get("confirmed_new") is True}
    for i, j in enumerate(_list(st.get("jira"), "jira")):
        if not isinstance(j, dict):
            raise Bad("jira[%d] is not an object" % i)
        key = _str(j.get("key"), "jira[%d].key" % i, 40)
        if not ISSUE_KEY.match(key):
            raise Bad("jira[%d].key is not an issue key" % i)
        labels = [_str(x, "jira[%d].labels" % i, 255) for x in _list(j.get("labels"), "jira[%d].labels" % i)]
        links = [_str(x, "jira[%d].links" % i, 2000) for x in _list(j.get("links"), "jira[%d].links" % i)]
        out["jira"].append({"key": key, "summary": _str(j.get("summary"), "jira[%d].summary" % i, 255, False),
                            "issuetype": _str(j.get("issuetype"), "jira[%d].issuetype" % i, 60, False),
                            "labels": labels, "links": links})
    for i, p in enumerate(_list(st.get("pages"), "pages")):
        if not isinstance(p, dict):
            raise Bad("pages[%d] is not an object" % i)
        pid = str(p.get("id") if p.get("id") is not None else "")
        if not PAGE_ID.match(pid):
            raise Bad("pages[%d].id is not a page id" % i)
        ver = p.get("version")
        if ver is not None and (isinstance(ver, bool) or not isinstance(ver, int) or ver < 1):
            raise Bad("pages[%d].version is not a version number" % i)
        keys = [_str(x, "pages[%d].jira_keys" % i, 40) for x in _list(p.get("jira_keys"), "pages[%d].jira_keys" % i)]
        out["pages"].append({"id": pid, "title": _str(p.get("title"), "pages[%d].title" % i, 255),
                             "url": _str(p.get("url"), "pages[%d].url" % i, 2000, False),
                             "labels": [_str(x, "pages[%d].labels" % i, 255)
                                        for x in _list(p.get("labels"), "pages[%d].labels" % i)],
                             "version": ver, "jira_keys": keys})
    return out


def read_record(note):
    """The note's `epic_chain` field as a dict ({} when the note has none) — raises Bad on a note that does not read."""
    if not note:
        return {}
    try:
        _, fm, _ = nt.read_note(note)
    except nt.Bad as e:
        raise Bad(str(e))
    m = re.search(r"^epic_chain[ \t]*:[ \t]*\n((?:[ \t]+\S.*\n?)+)", fm, re.M)
    if not m:
        return {}
    rec = {}
    for line in m.group(1).split("\n"):
        mm = re.match(r"^[ \t]+(%s)[ \t]*:[ \t]*\"?([^\"]*?)\"?[ \t]*$" % "|".join(FIELDS), line)
        if mm:
            rec[mm.group(1)] = mm.group(2)
    if rec.get("epic_key") and not ISSUE_KEY.match(rec["epic_key"]):
        rec.pop("epic_key")
    if rec.get("confluence_page_id") and not PAGE_ID.match(rec["confluence_page_id"]):
        rec.pop("confluence_page_id")
    if rec.get("page_version"):
        rec["page_version"] = int(rec["page_version"]) if rec["page_version"].isdigit() else None
    if rec.get("draft_sha") and not SHA.match(rec["draft_sha"]):
        rec.pop("draft_sha")
    return rec


# ------------------------------------------------------------------ plan
def links_to(epic, page):
    """True when one of the Epic's remote links is this page: its URL as read, or any URL of the page's id."""
    pat = re.compile(r"/pages/%s(?:[/?#]|$)|[?&]pageId=%s(?:[&#]|$)" % (page["id"], page["id"]))
    return any((page["url"] and u == page["url"]) or pat.search(u) for u in epic["links"])


def _is_epic(j):
    return norm(j["issuetype"]) in ("", "epic", "епік", "эпик")


def plan(st, rec, draft_sha):
    name, project = st["name"], st["project"]
    findings, actions = [], []

    def find(kind, **kw):
        findings.append(dict(kind=kind, **kw))

    quarter = st["quarter"] if QUARTER.match(st["quarter"] or "") else ""
    if not st["quarter"]:
        find("no_quarter")
    elif not quarter:
        find("bad_quarter", value=st["quarter"])
    goal = st["goal"] if ISSUE_KEY.match(st["goal"] or "") else ""
    if not st["goal"]:
        find("no_goal")
    elif not goal:
        find("bad_goal", value=st["goal"])

    # — Jira: the recorded key first, else the epics of this name
    rec_key, rec_page = rec.get("epic_key", ""), rec.get("confluence_page_id", "")
    if rec_key:
        jira = [j for j in st["jira"] if j["key"] == rec_key]
        if not jira:
            find("recorded_gone", key=rec_key)
    else:
        same = [j for j in st["jira"] if same_name(j["summary"], name)]
        for j in same:
            if not _is_epic(j):
                find("not_epic", key=j["key"], issuetype=j["issuetype"])
        jira = [j for j in same if _is_epic(j)]
    if len(jira) > 1:
        find("ambiguous_jira", candidates=[j["key"] for j in jira])
    epic = jira[0] if len(jira) == 1 else None
    key = epic["key"] if epic else ""

    # — Confluence: the recorded page first, else the page whose title carries the key, else the one of this name
    if rec_page:
        pages = [p for p in st["pages"] if p["id"] == rec_page]
        if not pages:
            find("recorded_gone", page=rec_page)
    else:
        pages = [p for p in st["pages"] if key and (parse_title(p["title"]) or ("",))[0] == key]
        if not pages:
            pages = [p for p in st["pages"]
                     if (not parse_title(p["title"]) and same_name(p["title"], name))
                     or (parse_title(p["title"]) and page_name_is(parse_title(p["title"])[1], name)
                         and (not key or parse_title(p["title"])[0] == key))]
    if not pages and key and not rec_page:                     # a page of this name that names another Epic: ask
        other = [p for p in st["pages"] if parse_title(p["title"]) and page_name_is(parse_title(p["title"])[1], name)]
        if other:
            find("ambiguous_page", candidates=[p["id"] for p in other], names_other_epic=True)
            pages = other + [None]
    if len(pages) > 1:
        if not any(f["kind"] == "ambiguous_page" for f in findings):
            find("ambiguous_page", candidates=[p["id"] for p in pages])
    page = pages[0] if len(pages) == 1 else None
    pages = [p for p in pages if p]

    # a page by the convention names its Epic: that Epic, when the state holds it, is this one
    if page and not epic and not rec_key and len(jira) <= 1:
        parsed = parse_title(page["title"])
        cand = [j for j in st["jira"] if parsed and j["key"] == parsed[0] and _is_epic(j)]
        if cand:
            epic, key = cand[0], cand[0]["key"]

    # nothing of this name, but an Epic or a page of a similar one: ask, never a second one (since v4.26.1)
    # the PM's «це новий» (`confirmed_new`) keeps the doubt in the preview without stopping the run
    if not rec_key and not rec_page:
        near_j = [j["key"] for j in st["jira"] if not epic and _is_epic(j) and similar(j["summary"], name)]
        near_p = [p["id"] for p in st["pages"] if not page and p not in pages
                  and similar((parse_title(p["title"]) or (None, p["title"]))[1], name)]
        for where, cand in (("jira", near_j), ("page", near_p)):
            if cand:
                find("similar_name", where=where, candidates=cand, confirmed_new=st["confirmed_new"])
    stop = [f for f in findings if f["kind"] in ("ambiguous_page", "recorded_gone")
            or (f["kind"] == "similar_name" and not f["confirmed_new"])]

    if len(jira) > 1 or stop:
        return {"state": "ambiguous", "epic_key": key or None, "page_id": page["id"] if page else None,
                "title": None, "actions": [], "findings": findings}
    if key and ISSUE_KEY.match(key).group(1) != project:
        find("other_project", key=key)

    title = title_for(key or NEW_KEY, name)
    want_labels = ["epic"] + ([quarter] if quarter else [])

    # — the Epic
    if not epic:
        inputs = {"projectKey": project, "summary": name, "issueType": "Epic"}
        if quarter:
            inputs["labels"] = [quarter]
        if goal:
            inputs["parent"] = goal
        actions.append({"op": "create_epic", "inputs": inputs})
    else:
        if not same_name(epic["summary"], name):
            find("name_drift", where="jira", now=epic["summary"], name=name)
        if quarter and quarter not in epic["labels"]:
            actions.append({"op": "edit_epic_labels", "issue": key, "labels": epic["labels"] + [quarter]})

    # — the page
    link_title = title                    # the link names the page as it will be titled after this run
    if not page:
        actions.append({"op": "create_page", "title": title, "labels": want_labels, "links_to": key or NEW_KEY,
                        "draft_sha": draft_sha})
    else:
        reasons, hold = [], False
        parsed = parse_title(page["title"])
        if not parsed:
            find("off_convention", title=page["title"])
        elif key and parsed[0] != key:
            find("off_convention", title=page["title"], key=key)
        elif not page_name_is(parsed[1], name):
            find("name_drift", where="page", now=parsed[1], name=name)
        if not (parsed and key and parsed[0] == key):
            # only a title off the convention is renamed; a drift of the name is a finding the PM decides (§4)
            reasons.append("title")
        else:
            link_title = page["title"]
        if not key or key not in page["jira_keys"]:
            reasons.append("link")
        if draft_sha and draft_sha != rec.get("draft_sha"):
            reasons.append("content")
        if rec.get("page_version") and page["version"] and page["version"] > rec["page_version"]:
            find("page_edited", page=page["id"], recorded=rec["page_version"], now=page["version"])
            hold = "content" in reasons
        if reasons:
            # a title already by the convention stays as the team wrote it (its area segments too)
            actions.append({"op": "update_page", "page": page["id"],
                            "title": title if "title" in reasons else page["title"], "reasons": reasons,
                            "links_to": key or NEW_KEY, "hold": hold,
                            "draft_sha": draft_sha if "content" in reasons else None})
        missing = [lb for lb in want_labels if lb not in page["labels"]]
        if missing:
            actions.append({"op": "add_page_labels", "page": page["id"], "labels": missing})

    # — the link from the Epic to the page
    recorded = bool(epic and page and rec.get("epic_key") == key and rec.get("confluence_page_id") == page["id"])
    if not (epic and page and (links_to(epic, page) or (recorded and not epic["links"]))):
        actions.append({"op": "link_issue_to_page", "issue": key or NEW_KEY,
                        "page": page["id"] if page else "$page_id", "title": link_title})

    if not epic:
        state = "page_only" if page else "none"
    elif not page:
        state = "jira_only"
    elif any(a["op"] == "link_issue_to_page" or "link" in a.get("reasons", ()) for a in actions):
        state = "unlinked"
    else:
        state = "linked"
    return {"state": state, "epic_key": key or None, "page_id": page["id"] if page else None, "title": title,
            "actions": actions, "findings": findings}


# ------------------------------------------------------------------ commands
def cmd_plan(a):
    st = load_state(a.state)
    rec = read_record(a.note)
    sha = None
    if a.draft:
        try:
            with open(a.draft, encoding="utf-8") as f:
                sha = fingerprint(f.read())
        except OSError as e:
            raise Bad("the draft does not read: %s" % (e.strerror or type(e).__name__))
        except UnicodeDecodeError:
            raise Bad("the draft is not UTF-8 text")
    out = plan(st, rec, sha)
    result(ok=True, **out)
    return 0


def cmd_record(a):
    if not ISSUE_KEY.match(a.key or ""):
        raise Bad("--key is not an issue key")
    if (a.page_id is None) != (a.version is None):
        raise Bad("--page-id and --version go together")
    if a.page_id is not None and not PAGE_ID.match(a.page_id):
        raise Bad("--page-id is not a page id")
    if a.version is not None and a.version < 1:
        raise Bad("--version is not a version number")
    sha = ""
    if a.draft:
        try:
            with open(a.draft, encoding="utf-8") as f:
                sha = fingerprint(f.read())
        except (OSError, UnicodeDecodeError):
            raise Bad("the draft does not read")
    elif a.keep_sha:
        sha = read_record(a.note).get("draft_sha", "")
    try:
        text, _, _ = nt.read_note(a.note)
    except nt.Bad as e:
        raise Bad(str(e))
    day = datetime.date.today().isoformat()
    vals = {"epic_key": a.key, "confluence_page_id": a.page_id or "",
            "page_version": str(a.version) if a.version else "", "draft_sha": sha,
            "recorded": day}

    def block(eol):
        lines = ["epic_chain:"]
        for f in FIELDS:
            if vals[f]:
                v = vals[f]
                lines.append('  %s: "%s"' % (f, v) if f in ("confluence_page_id", "draft_sha") else "  %s: %s" % (f, v))
        return eol.join(lines) + eol

    try:
        pub.write_field(a.note, text, False, "epic_chain", block)
    except OSError as e:
        result(ok=False, error="the note cannot be written: %s" % (e.strerror or type(e).__name__))
        return 1
    result(ok=True, note=a.note, **{f: vals[f] for f in FIELDS if vals[f]})
    return 0


def cmd_schema(_a):
    result(ok=True, states=list(STATES), ops=list(OPS), findings=list(FINDINGS), fields=list(FIELDS),
           commands=list(COMMANDS))
    return 0


def check_protocol(root):
    """Errors for validate-consistency.sh check 33 — the protocol, the script and the skills that cite it agree."""
    errs, texts = [], {}
    for rel in ("references/epic-chain-protocol.md", "references/planning-core.md",
                "skills/roadmap-architect/SKILL.md", "skills/write-concept/SKILL.md", "skills/task-creator/SKILL.md"):
        try:
            with open(os.path.join(root, rel), encoding="utf-8") as fh:
                texts[rel] = fh.read()
        except OSError:
            errs.append("%s is missing" % rel)
    proto = texts.get("references/epic-chain-protocol.md")
    if proto is None:
        return errs
    for rel in ("references/planning-core.md", "skills/roadmap-architect/SKILL.md", "skills/write-concept/SKILL.md",
                "skills/task-creator/SKILL.md"):
        if rel in texts and "epic-chain-protocol.md" not in texts[rel]:
            errs.append("%s does not cite references/epic-chain-protocol.md" % rel)
    for head, header, names, what in (
            ("4. States", r"\| State \| What \|", STATES, "STATES"),
            ("4. States", r"\| Finding \| What \|", FINDINGS, "FINDINGS"),
            ("6. Writes", r"\| Operation \| v2 call \|", OPS, "OPS"),
            ("7. The second run", r"\| Field \| What \|", FIELDS, "FIELDS"),
            ("10. The script", r"\| Command \| What \|", COMMANDS, "COMMANDS")):
        rows = [nt.tick(r[0]) or "?" for r in nt.table_after(nt.section(proto, head), header)]
        if what == "COMMANDS":
            rows = [nt.cmd_name(r[0]) for r in nt.table_after(nt.section(proto, head), header)]
        if rows != list(names):
            errs.append("epic-chain-protocol.md §%s: %s ≠ epic_chain.py %s %s" % (
                head.split(".")[0], "|".join(rows) or "(no table)", what, "|".join(names)))
    return errs


def main(argv=None):
    ap = argparse.ArgumentParser(prog="epic_chain.py", description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("plan")
    p.add_argument("--state", required=True)
    p.add_argument("--note")
    p.add_argument("--draft")
    p = sub.add_parser("record")
    p.add_argument("--note", required=True)
    p.add_argument("--key", required=True)
    p.add_argument("--page-id")
    p.add_argument("--version", type=int)
    g = p.add_mutually_exclusive_group()
    g.add_argument("--draft")
    g.add_argument("--keep-sha", action="store_true")
    sub.add_parser("schema")
    try:
        a = ap.parse_args(argv)
    except SystemExit as e:
        return 2 if e.code else 0
    try:
        return {"plan": cmd_plan, "record": cmd_record, "schema": cmd_schema}[a.cmd](a)
    except Bad as e:
        result(ok=False, error=str(e))
        return 2


if __name__ == "__main__":
    sys.exit(main())
