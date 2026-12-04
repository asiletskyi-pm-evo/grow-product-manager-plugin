#!/usr/bin/env python3
"""design_snapshot.py — what changed in a Figma frame, or in a state of a prototype, since it was last seen: a
snapshot of its layers (or rendered elements) and texts, and the difference of it as it is now against it
(references/change-sync-protocol.md §12, since v4.25.0; prototypes since v4.26.0).

The Figma connector has no version history: it reads a frame only as it is now. Neither does an artifact a designer
prototypes in. So the plugin keeps what it saw — when a design is handed off or reviewed, and after each sync — and
the next sync compares the frame read again with that snapshot.

  snapshot  the frame's layers as one normalized file (`<store>/<fileKey>/<node>.json`, the one before kept as
            `.prev.json`), from the rows of the read-only Figma script (`--rows`, protocol §12) or, without it, from
            the code `get_design_context` returns (`--code`); with `--note`, the frame's line in the note's field
            `design_frames`; a prototype's state (`--artifact --state --render`) from the rows of the
            extractor run in a browser on the rendered prototype (protocol §12, «A prototype»)
  diff      the frame now against its snapshot: a text changed, a layer added, removed, moved, shown or hidden, a
            component swapped — each with its link to the node — and, with `--page`, the requirements items whose text
            quotes the old or the new text (a quote, never a guess by meaning); writes nothing
  schema    the sources, kinds, results, findings and commands the protocol must agree with (check 36)

Read text comes in files, never on the command line. Every command ends with one `DESIGN_RESULT {json}` line. Stdlib
only (Python 3.9). Exit 0; 2 for a wrong argument or a file that does not read; 1 when the snapshot or the note
cannot be written.
"""
import argparse, bisect, datetime, difflib, hashlib, html, json, os, re, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import note_table as nt  # noqa: E402  — reading a note, protocol tables
import publications as pub  # noqa: E402  — write_field

SCHEMA = "design-snapshot/1"
SOURCES = ("plugin", "code", "render")
KINDS = ("text_changed", "added", "removed", "moved", "visibility", "swapped", "renamed", "recreated")
MINOR = ("renamed", "recreated")              # listed, never proposed as a change of the requirements
RESULTS = ("first", "same", "changed", "blocked")
FINDINGS = ("frame_mismatch", "source_differs", "empty_frame", "weak_ids")
COMMANDS = ("snapshot", "diff", "schema")
FIELD = "design_frames"

FILE_KEY = re.compile(r"^[0-9A-Za-z]{22,128}$")
FRAME_ID = re.compile(r"^\d+[:-]\d+$")
NODE_ID = re.compile(r"^(?:\d+:\d+|I\d+:\d+(?:;\d+:\d+)+)$")
CODE_ID = re.compile(r"^[A-Za-z][A-Za-z0-9_]{0,80}#\d{1,5}(?:\.[A-Za-z_][A-Za-z0-9_]{0,80})?$")
ARTIFACT_ID = re.compile(r"^[0-9A-Za-z][0-9A-Za-z_-]{5,127}$")
STATE = re.compile(r"^[a-z0-9][a-z0-9_.-]{0,40}(?:/[a-z0-9][a-z0-9_.-]{0,40}){0,5}$")
_SEG = r"(?:#[\w-]{1,80}|[a-z][a-z0-9-]{0,30}:\d{1,5})"
DOM_ID = re.compile(r"^%s(?:>%s){0,80}(?:/%s(?:>%s){0,80}){0,3}$" % (_SEG, _SEG, _SEG, _SEG))
DOM_TAG = re.compile(r"^[a-z][a-z0-9-]{0,30}$")
LANDMARKS = {"header", "nav", "main", "aside", "section", "article", "footer", "dialog", "form", "li", "table", "tr",
             "iframe"}
SINGLE = {"header", "nav", "main", "aside", "footer", "iframe"}  # named without their number when it is the first
PROTO = "proto:"
MAX_NODES = 5000
MAX_TEXT = 2000
TEXT_TAGS = {"p", "span", "h1", "h2", "h3", "h4", "h5", "h6", "label", "a", "li", "button"}
SKIP_PROPS = {"className", "style", "key", "ref", "id"}


class Bad(Exception):
    pass


def result(**kw):
    print("DESIGN_RESULT " + json.dumps(kw, ensure_ascii=False))


def squash(s):
    """A text as compared: runs of white space as one space, the ends trimmed. Case and punctuation count — copy is
    the thing that changed."""
    return re.sub(r"\s+", " ", str(s or "")).strip()


def read_file(path, what):
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except OSError as e:
        raise Bad("%s does not read: %s" % (what, e.strerror or type(e).__name__))
    except UnicodeDecodeError:
        raise Bad("%s is not UTF-8 text" % what)


def frame_id(node):
    if not FRAME_ID.match(node or ""):
        raise Bad("--node is not a node id like 12:34")
    return node.replace("-", ":")


# ------------------------------------------------------------------ input: the Figma script's rows
def from_rows(text, node):
    """Nodes of the frame from the read-only script of protocol §12: [{id, type, name, parent, index, text?,
    component?, hidden?}] (or {"rows": [...]}) — the frame first or anywhere, its subtree kept."""
    try:
        raw = json.loads(text)
    except json.JSONDecodeError:
        raise Bad("--rows is not JSON")
    if isinstance(raw, dict):
        raw = raw.get("rows")
    if not isinstance(raw, list) or not raw:
        raise Bad("--rows is not a list of nodes")
    if len(raw) > MAX_NODES:
        raise Bad("--rows has more than %d nodes — name a smaller frame" % MAX_NODES)
    nodes = []
    for i, r in enumerate(raw):
        if not isinstance(r, dict):
            raise Bad("--rows[%d] is not an object" % i)
        nid = r.get("id")
        if not isinstance(nid, str) or not NODE_ID.match(nid):
            raise Bad("--rows[%d].id is not a Figma node id" % i)
        typ = r.get("type")
        if not isinstance(typ, str) or not re.match(r"^[A-Z_]{1,40}$", typ):
            raise Bad("--rows[%d].type is not a node type" % i)
        par = r.get("parent")
        if par is not None and not (isinstance(par, str) and NODE_ID.match(par)):
            raise Bad("--rows[%d].parent is not a node id" % i)
        idx = r.get("index", 0)
        if not isinstance(idx, int) or isinstance(idx, bool) or idx < 0:
            raise Bad("--rows[%d].index is not a position" % i)
        n = {"id": nid, "type": typ, "name": str(r.get("name") or "")[:200], "parent": par, "index": idx}
        if typ == "TEXT":
            if not isinstance(r.get("text"), str):
                raise Bad("--rows[%d] is a TEXT node without its text" % i)
            n["text"] = r["text"][:MAX_TEXT]
        if isinstance(r.get("component"), str):
            n["component"] = r["component"][:200]
        if r.get("hidden") is True:
            n["hidden"] = True
        nodes.append(n)
    ids = [n["id"] for n in nodes]
    if len(set(ids)) != len(ids):
        raise Bad("--rows names one node twice")
    if node not in ids:
        raise Bad("--rows does not hold the frame %s" % node)
    return subtree(nodes, node)


def subtree(nodes, root):
    kids = {}
    for n in nodes:
        kids.setdefault(n["parent"], []).append(n)
    by_id = {n["id"]: n for n in nodes}
    out, stack = [], [by_id[root]]
    while stack:
        n = stack.pop()
        out.append(n)
        stack.extend(sorted(kids.get(n["id"], []), key=lambda c: c["index"], reverse=True))
    out[0] = dict(out[0], parent=None, index=0)
    return out


# ------------------------------------------------------------------ input: get_design_context code
TAG = re.compile(r"""<(/?)([A-Za-z][\w.]*)((?:\s+[\w:.-]+(?:\s*=\s*(?:"[^"]*"|'[^']*'|\{(?:[^{}]|\{[^{}]*\})*\}))?)*)\s*(/?)>""")
ATTR = re.compile(r"""([\w:.-]+)(?:\s*=\s*("[^"]*"|'[^']*'|\{(?:[^{}]|\{[^{}]*\})*\}))?""")


def _attrs(s):
    out = {}
    for m in ATTR.finditer(s or ""):
        v = m.group(2)
        if v is None:
            out[m.group(1)] = True
        elif v[0] in "\"'":
            out[m.group(1)] = html.unescape(v[1:-1])
        else:
            lit = re.match(r"""^\{\s*(?:"([^"]*)"|'([^']*)'|`([^`$]*)`)\s*\}$""", v)
            out[m.group(1)] = (lit.group(1) or lit.group(2) or lit.group(3) or "") if lit else None
    return out


def _jsx_text(raw):
    """JSX text as rendered: string literals kept, other expressions dropped, each line trimmed and joined."""
    raw = re.sub(r"""\{\s*(?:"([^"]*)"|'([^']*)')\s*\}""", lambda m: m.group(1) if m.group(1) is not None else m.group(2), raw)
    expr = bool(re.search(r"\{[^{}]*\}", raw))
    raw = re.sub(r"\{[^{}]*\}", "", raw)
    lines = [ln.strip() for ln in raw.split("\n")]
    return html.unescape(" ".join(ln for ln in lines if ln)), expr


def from_code(text, node):
    """Nodes of the frame from the code `get_design_context` returns: an element with `data-node-id` is a node (a text
    element's literal text its text), a component call in the frame's body is an instance whose string props are its
    texts. An instance's id there is its component and its place (`CardRow#2`), not Figma's — finding `weak_ids`."""
    start = re.search(r'data-node-id="%s"' % re.escape(node), text)
    if not start:
        raise Bad("--code does not hold the frame %s" % node)
    m = re.search(r"export\s+default\s+function", text)
    body = text[m.start():] if m and m.start() < start.start() else text
    nodes, stack, seen, count = [], [], set(), {}
    pos, root_open = 0, False
    for t in TAG.finditer(body):
        between = body[pos:t.start()]
        pos = t.end()
        for e in reversed(stack):
            if e.get("buf") is not None:
                e["buf"].append(between)
                break
        closing, tag, attrs_s, selfclose = t.group(1), t.group(2), t.group(3), t.group(4)
        if closing:
            while stack:
                e = stack.pop()
                if e.get("buf") is not None:
                    txt, expr = _jsx_text("".join(e["buf"]))
                    if txt:
                        e["node"]["type"], e["node"]["text"] = "TEXT", txt[:MAX_TEXT]
                    elif expr:
                        e["node"]["drop"] = True
                if e["tag"] == tag:
                    break
            if root_open and not any(e.get("node") for e in stack):
                break
            continue
        a = _attrs(attrs_s)
        nid = a.get("data-node-id") if isinstance(a.get("data-node-id"), str) else None
        parent = next((e["node"]["id"] for e in reversed(stack) if e.get("node")), None)
        if not root_open:
            if nid != node:
                continue
            root_open = True
        entry = {"tag": tag}
        if nid and NODE_ID.match(nid) and nid not in seen:
            seen.add(nid)
            n = {"id": nid, "type": "FRAME", "name": str(a.get("data-name") or "")[:200], "parent": parent}
            nodes.append(n)
            entry["node"] = n
            if tag.lower() in TEXT_TAGS:
                entry["buf"] = []
        elif tag[:1].isupper() and parent:
            count[tag] = count.get(tag, 0) + 1
            iid = "%s#%d" % (tag, count[tag])
            n = {"id": iid, "type": "INSTANCE", "name": str(a.get("data-name") or tag)[:200], "parent": parent,
                 "component": tag}
            nodes.append(n)
            for k, v in a.items():
                if k in SKIP_PROPS or k.startswith("data-") or not isinstance(v, str) or not v.strip():
                    continue
                if not re.match(r"^[A-Za-z_][A-Za-z0-9_]{0,80}$", k):
                    continue
                nodes.append({"id": "%s.%s" % (iid, k), "type": "TEXT", "name": k, "parent": iid, "text": v[:MAX_TEXT]})
            entry["node"] = n
        if selfclose:
            if entry.get("node") is not None and nid == node:
                break
            continue
        stack.append(entry)
        if len(nodes) > MAX_NODES:
            raise Bad("--code has more than %d nodes — name a smaller frame" % MAX_NODES)
    nodes = [n for n in nodes if not n.pop("drop", False)]    # a text element that only shows a prop: no text
    sib = {}
    for n in nodes:
        n["index"] = sib.get(n["parent"], 0)
        sib[n["parent"]] = n["index"] + 1
    return subtree(nodes, node)


# ------------------------------------------------------------------ input: a rendered prototype's rows
def from_render(text, state):
    """(nodes, url) of one state of a prototype from the extractor of protocol §12 «A prototype», run in a browser in
    the page and in each of its frames: [{id, tag, text?, label?, hidden?}] in reading order, or {"rows": [...],
    "label": the state as the PM reads it, "url": the prototype's link} — read text stays in the file. The
    id is the element's path in the page (a frame's path, `/`, the path inside it) — a place, not an identity, so
    the difference pairs elements by order and text (`weak_ids`). An element's text is its own text and its labels
    (aria-label, title, alt, a tooltip), joined by « · »."""
    try:
        raw = json.loads(text)
    except json.JSONDecodeError:
        raise Bad("--render is not JSON")
    label, url = state, ""
    if isinstance(raw, dict):
        if raw.get("label") is not None:
            if not isinstance(raw["label"], str) or not squash(raw["label"]):
                raise Bad("--render's label is not a text")
            label = squash(raw["label"])[:200]
        if raw.get("url") is not None:
            if not isinstance(raw["url"], str) or not re.match(r"^https://[^\s\"'<>`]{1,500}$", raw["url"]):
                raise Bad("--render's url is not an https link")
            url = raw["url"]
        raw = raw.get("rows")
    if not isinstance(raw, list):
        raise Bad("--render is not a list of elements")
    if len(raw) > MAX_NODES:
        raise Bad("--render has more than %d elements — name a smaller state" % MAX_NODES)
    nodes = [{"id": "state", "type": "STATE", "name": label, "parent": None, "index": 0}]
    seen = set()
    for i, r in enumerate(raw):
        if not isinstance(r, dict):
            raise Bad("--render[%d] is not an object" % i)
        rid, tag = r.get("id"), r.get("tag")
        if not isinstance(rid, str) or len(rid) > 1500 or not DOM_ID.match(rid):
            raise Bad("--render[%d].id is not an element's path" % i)
        if rid in seen:
            raise Bad("--render names one element twice")
        seen.add(rid)
        if not isinstance(tag, str) or not DOM_TAG.match(tag):
            raise Bad("--render[%d].tag is not a tag" % i)
        parts = []
        for k in ("text", "label"):
            v = r.get(k)
            if v is not None and not isinstance(v, str):
                raise Bad("--render[%d].%s is not a text" % (i, k))
            v = squash(v)
            if v and v not in parts:
                parts.append(v)
        if not parts:
            continue
        n = {"id": rid, "type": tag.upper(), "name": squash(r.get("label"))[:200], "parent": "state",
             "index": len(nodes) - 1, "text": " · ".join(parts)[:MAX_TEXT]}
        if r.get("hidden") is True:
            n["hidden"] = True
        nodes.append(n)
    return nodes, url


# ------------------------------------------------------------------ the snapshot file
def store_dir(arg):
    return os.path.expanduser(arg or os.path.join("~", ".grow-pm", "design-snapshots"))


def snap_path(store, key, node):
    return os.path.join(store, key, node.replace(":", "-").replace("/", "+") + ".json")


def fingerprint(nodes):
    return hashlib.sha256(json.dumps(nodes, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()


def load_snapshot(path):
    try:
        raw = json.loads(read_file(path, "the snapshot"))
    except json.JSONDecodeError:
        raise Bad("the snapshot %s is not JSON" % path)
    if not isinstance(raw, dict) or raw.get("schema") != SCHEMA or not isinstance(raw.get("nodes"), list):
        raise Bad("the snapshot %s is not a %s file" % (path, SCHEMA))
    if raw.get("source") not in SOURCES:
        raise Bad("the snapshot %s names no known source" % path)
    ids = set()
    for n in raw["nodes"]:
        if not (isinstance(n, dict) and isinstance(n.get("id"), str) and isinstance(n.get("type"), str)
                and isinstance(n.get("name"), str) and isinstance(n.get("index"), int)
                and (n.get("parent") is None or isinstance(n.get("parent"), str))
                and (n.get("text") is None or isinstance(n.get("text"), str))) or n["id"] in ids:
            raise Bad("the snapshot %s has a node that does not read — take a new one" % path)
        ids.add(n["id"])
    if raw["nodes"] and raw["nodes"][0].get("parent") is not None:
        raise Bad("the snapshot %s does not start at its frame — take a new one" % path)
    return raw


def read_now(a, node):
    if bool(a.rows) == bool(a.code):
        raise Bad("give the frame as --rows (the Figma script's rows) or --code (get_design_context), one of them")
    if a.rows:
        return "plugin", from_rows(read_file(a.rows, "--rows"), node)
    return "code", from_code(read_file(a.code, "--code"), node)


def target(a):
    """(source, key, node, nodes, the note's key, the link) — a Figma frame (`--file-key --node` and `--rows` or
    `--code`) or a prototype's state (`--artifact --state --render`), never a mix."""
    proto = [x for x in (a.artifact, a.state, a.render) if x]
    if proto:
        if len(proto) < 3 or a.file_key or a.node or a.rows or a.code:
            raise Bad("a prototype's state is --artifact A --state S --render FILE, without the Figma arguments")
        if not ARTIFACT_ID.match(a.artifact):
            raise Bad("--artifact is not an artifact id")
        if not STATE.match(a.state):
            raise Bad("--state is not a state name like 1200/2/4")
        nodes, url = from_render(read_file(a.render, "--render"), a.state)
        return "render", a.artifact, a.state, nodes, PROTO + a.artifact, url
    if not (a.file_key and a.node):
        raise Bad("name the frame (--file-key K --node ID) or the prototype's state (--artifact A --state S)")
    if not FILE_KEY.match(a.file_key):
        raise Bad("--file-key is not a Figma file key")
    node = frame_id(a.node)
    source, nodes = read_now(a, node)
    return source, a.file_key, node, nodes, a.file_key, ""


def cmd_snapshot(a):
    source, key, node, nodes, note_key, _ = target(a)
    path = snap_path(store_dir(a.store), key, node)
    sha = fingerprint(nodes)
    prior = None
    if os.path.exists(path):
        try:
            prior = load_snapshot(path)
        except Bad:
            prior = None
    snap = {"schema": SCHEMA, "file_key": key, "node_id": node, "frame_name": nodes[0]["name"],
            "source": source, "taken": datetime.date.today().isoformat(), "sha": sha, "nodes": nodes}
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        if os.path.exists(path):
            os.replace(path, path[:-5] + ".prev.json")
        fd, tmp = tempfile.mkstemp(prefix=".snap-", dir=os.path.dirname(path))
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(snap, f, ensure_ascii=False, indent=1)
            f.write("\n")
        os.replace(tmp, path)
    except OSError as e:
        result(ok=False, error="the snapshot cannot be written: %s" % (e.strerror or type(e).__name__))
        return 1
    frames, error = write_frames(a.note, note_key, node, snap["taken"]) if a.note else (None, None)
    extra = {"error": error} if error else {}
    result(ok=not error, path=path, source=source, frame=snap["frame_name"], nodes=len(nodes),
           texts=sum(1 for n in nodes if "text" in n), sha=sha, unchanged=bool(prior and prior.get("sha") == sha),
           note=a.note, design_frames=frames, **extra)
    return 1 if error else 0


def read_frames(note):
    """[(fileKey, node, day)] of the note's field `design_frames` ([] when none); a prototype's line is
    `proto:<artifact> <state> <day>`."""
    try:
        _, fm, _ = nt.read_note(note)
    except nt.Bad as e:
        raise Bad(str(e))
    m = re.search(r"^%s[ \t]*:[ \t]*\n((?:[ \t]+-.*\n?)+)" % FIELD, fm, re.M)
    out = []
    for line in (m.group(1).split("\n") if m else []):
        lm = re.match(r"^[ \t]+-[ \t]*\"?([0-9A-Za-z]{22,128}) (\d+:\d+) (\d{4}-\d{2}-\d{2})\"?[ \t]*$", line) or \
            re.match(r"^[ \t]+-[ \t]*\"?(proto:[0-9A-Za-z][0-9A-Za-z_-]{5,127}) (\S{1,250}) (\d{4}-\d{2}-\d{2})\"?[ \t]*$",
                     line)
        if lm and (not lm.group(1).startswith(PROTO) or STATE.match(lm.group(2))):
            out.append(lm.groups())
    return out


def write_frames(note, key, node, day):
    """(the field's lines, None) after the frame's line is put into `design_frames`, or (None, the error)."""
    try:
        text, _, _ = nt.read_note(note)
        frames = [f for f in read_frames(note) if (f[0], f[1]) != (key, node)] + [(key, node, day)]
    except (nt.Bad, Bad) as e:
        return None, str(e)
    lines = ["%s %s %s" % f for f in frames]

    def block(eol):
        return eol.join([FIELD + ":"] + ['  - "%s"' % s for s in lines]) + eol

    try:
        pub.write_field(note, text, False, FIELD, block)
    except OSError as e:
        return None, "the note cannot be written: %s" % (e.strerror or type(e).__name__)
    return lines, None


# ------------------------------------------------------------------ the difference
def link(key, nid, frame):
    """The node's link: an instance's inner layer opens its instance; a code-made id opens the frame."""
    m = re.match(r"^I(\d+:\d+);", nid)
    target = m.group(1) if m else nid
    if not re.match(r"^\d+:\d+$", target):
        target = frame
    return "https://www.figma.com/design/%s/?node-id=%s" % (key, target.replace(":", "-"))


def _texts(nid, kids, by_id):
    out, stack = [], [nid]
    while stack:
        n = by_id[stack.pop(0)]
        if "text" in n:
            out.append(n["text"])
        stack[0:0] = [c["id"] for c in kids.get(n["id"], [])]
    return out


def _kids(nodes):
    kids = {}
    for n in nodes:
        kids.setdefault(n["parent"], []).append(n)
    for v in kids.values():
        v.sort(key=lambda c: c["index"])
    return kids


def _path(nid, by_id):
    names = []
    n = by_id.get(nid)
    while n and n["parent"] is not None:
        names.append(n["name"] or n["type"].lower())
        n = by_id.get(n["parent"])
    return " › ".join(reversed(names))


def _inner(nid, kids, by_id):
    """A layer's own text is its before/after; a group's texts are listed under `texts`."""
    if "text" in by_id[nid]:
        return {}
    return {"texts": [squash(t) for t in _texts(nid, kids, by_id)]}


def _place(nid, by_id, kids):
    """Where a layer stands: its parent's path and its place among the parent's layers, from 1."""
    n = by_id[nid]
    sib = [c["id"] for c in kids.get(n["parent"], [])]
    return "%s, %d/%d" % (_path(n["parent"], by_id) or "frame", sib.index(nid) + 1, len(sib))


def _lcs_keep(a, b):
    """The ids of b that keep their order against a — both hold the same ids, so the longest common subsequence is the
    longest increasing run of b's places in a (O(n log n)); the rest moved."""
    pos = {x: k for k, x in enumerate(a)}
    seq = [pos[x] for x in b]
    tails, tail_at, prev = [], [], [-1] * len(seq)
    for k, v in enumerate(seq):
        lo = bisect.bisect_left(tails, v)
        if lo == len(tails):
            tails.append(v)
            tail_at.append(k)
        else:
            tails[lo], tail_at[lo] = v, k
        prev[k] = tail_at[lo - 1] if lo else -1
    keep, k = set(), tail_at[-1] if tail_at else -1
    while k != -1:
        keep.add(b[k])
        k = prev[k]
    return keep


def diff(before, after, key):
    """[{kind, id, name, path, before, after, texts?, link, minor?}] in the frame's order (protocol §12)."""
    bb, aa = {n["id"]: n for n in before}, {n["id"]: n for n in after}
    bk, ak = _kids(before), _kids(after)
    order = {n["id"]: i for i, n in enumerate(after)}
    border = {n["id"]: i for i, n in enumerate(before)}
    gone = [n["id"] for n in before if n["id"] not in aa]
    new = [n["id"] for n in after if n["id"] not in bb]
    top_gone = [i for i in gone if bb[i]["parent"] in aa or bb[i]["parent"] is None]
    top_new = [i for i in new if aa[i]["parent"] in bb or aa[i]["parent"] is None]
    out = []

    def entry(kind, nid, side, **kw):
        n = side[nid]
        e = {"kind": kind, "id": nid, "name": n["name"], "type": n["type"],
             "path": _path(nid, side), "link": link(key, nid, after[0]["id"])}
        e.update(kw)
        if kind in MINOR:
            e["minor"] = True
        return e

    for g in list(top_gone):                    # a layer deleted and made again as it was: not a change
        sig = (bb[g]["parent"], bb[g]["type"], bb[g]["name"], bb[g].get("component"), _texts(g, bk, bb))
        hit = next((x for x in top_new if (aa[x]["parent"], aa[x]["type"], aa[x]["name"], aa[x].get("component"),
                                           _texts(x, ak, aa)) == sig), None)
        if hit:
            out.append((order[hit], entry("recreated", hit, aa, before_id=g)))
            top_gone.remove(g)
            top_new.remove(hit)
    for g in top_gone:                          # in the frame's order: just after the layer that was before it
        prev = next((before[j]["id"] for j in range(border[g] - 1, -1, -1) if before[j]["id"] in aa), None)
        out.append((order.get(prev, 0) + 0.5 + border[g] / 1e6,
                    entry("removed", g, bb, before=squash(bb[g].get("text", "")), after="", **_inner(g, bk, bb))))
    for x in top_new:
        out.append((order[x], entry("added", x, aa, before="", after=squash(aa[x].get("text", "")),
                                    **_inner(x, ak, aa))))
    common = [n["id"] for n in after if n["id"] in bb]
    moved = set()
    for par in set(aa[i]["parent"] for i in common):
        bseq = [c["id"] for c in bk.get(par, []) if c["id"] in aa and aa[c["id"]]["parent"] == par]
        aseq = [c["id"] for c in ak.get(par, []) if c["id"] in bb and bb[c["id"]]["parent"] == par]
        keep = _lcs_keep(bseq, aseq)
        moved.update(i for i in aseq if i not in keep)
    for i in common:
        b, a = bb[i], aa[i]
        if b["parent"] != a["parent"]:
            moved.add(i)
        if "text" in b or "text" in a:
            if squash(b.get("text")) != squash(a.get("text")):
                out.append((order[i], entry("text_changed", i, aa, before=squash(b.get("text")),
                                            after=squash(a.get("text")))))
        if b.get("component") != a.get("component") and (b.get("component") or a.get("component")):
            out.append((order[i], entry("swapped", i, aa, before=b.get("component") or "",
                                        after=a.get("component") or "")))
        if bool(b.get("hidden")) != bool(a.get("hidden")):
            out.append((order[i], entry("visibility", i, aa, before="hidden" if b.get("hidden") else "shown",
                                        after="hidden" if a.get("hidden") else "shown")))
        if i in moved:
            own = {"text": squash(a["text"])} if "text" in a else _inner(i, ak, aa)
            out.append((order[i], entry("moved", i, aa, before=_place(i, bb, bk), after=_place(i, aa, ak), **own)))
        if b["name"] != a["name"] and i != after[0]["id"]:
            out.append((order[i], entry("renamed", i, aa, before=b["name"], after=a["name"])))
    out.sort(key=lambda p: (p[0], KINDS.index(p[1]["kind"])))
    return [e for _, e in out]


def _landmarks(rid):
    """An element's place as a reader names it: the landmarks on its path (a frame, a section, the third card)."""
    out = []
    for seg in re.split(r"[>/]", rid):
        m = re.match(r"^([a-z][a-z0-9-]*):(\d+)$", seg)
        if m and m.group(1) in LANDMARKS:
            out.append(m.group(1) if m.group(2) == "1" and m.group(1) in SINGLE else "%s %s" % m.groups())
    return " › ".join(out)


def _box(rid):
    """The landmark an element is in (the part of its path up to its last landmark), or "" for the page."""
    cut = 0
    for m in re.finditer(r"([a-z][a-z0-9-]*):\d+", rid):
        if m.group(1) in LANDMARKS:
            cut = m.end()
    return rid[:cut]


def _pairs(n, m, sim, floor=0.5):
    """The pairs (i, j) of two runs, in order, with the most similarity in all — only pairs at `floor` or above."""
    memo, raw = {}, sim

    def sim(i, j):
        if (i, j) not in memo:
            memo[i, j] = raw(i, j)
        return memo[i, j]

    score = [[0.0] * (m + 1) for _ in range(n + 1)]
    for i in range(n - 1, -1, -1):
        for j in range(m - 1, -1, -1):
            s = sim(i, j)
            score[i][j] = max(score[i + 1][j], score[i][j + 1], score[i + 1][j + 1] + s if s >= floor else 0)
    out, i, j = [], 0, 0
    while i < n and j < m:
        s = sim(i, j)
        if s >= floor and score[i][j] == score[i + 1][j + 1] + s:
            out.append((i, j))
            i, j = i + 1, j + 1
        elif score[i][j] == score[i + 1][j]:
            i += 1
        else:
            j += 1
    return out


def _ratio(a, b):
    return difflib.SequenceMatcher(None, a, b, autojunk=False).ratio()


def diff_render(before, after, url):
    """A prototype's state against its snapshot. Its elements have no ids, so they are paired by order and text in
    two steps: the landmarks (a card, a section) are aligned by their kind and texts — one only before is `removed`,
    only now `added`, each with its texts, the same one in another place `moved`; inside the landmarks paired, the
    elements are aligned the same way — another text in the same place is `text_changed`, the same text in another
    place `moved`, the same element shown or hidden `visibility`."""
    rb, ra = before[1:], after[1:]
    state = after[0]["name"]
    apos = {n["id"]: j for j, n in enumerate(ra)}
    bpos = {n["id"]: i for i, n in enumerate(rb)}
    paired = []                                 # (before, now) of the elements found again, for their order

    def line(n):
        return "%s|%s" % (n["type"], squash(n.get("text")))

    def boxes(rows):
        order, by = [], {}
        for n in rows:
            k = _box(n["id"])
            if k not in by:
                order.append(k)
                by[k] = []
            by[k].append(n)
        return [(k, by[k]) for k in order]

    def shape(k):
        return re.sub(r":\d+", "", " ".join(re.findall(r"([a-z][a-z0-9-]*:\d+)", k)))

    def bline(box):
        return shape(box[0]) + "\n" + "\n".join(line(n) for n in box[1])

    def place(n, rows):
        """Where an element stands, as a reader finds it: its landmarks and the text just before it."""
        k = next(i for i, x in enumerate(rows) if x["id"] == n["id"])
        prev = next((squash(x["text"]) for x in reversed(rows[:k]) if not x.get("hidden")), "")
        return "%s, %s" % (_landmarks(n["id"]) or "page", "after «%s»" % prev[:80] if prev else "first")

    def entry(kind, n, at, **kw):
        e = {"kind": kind, "id": n["id"], "name": n["name"], "type": n["type"],
             "path": " › ".join(x for x in (state, _landmarks(n["id"])) if x), "link": url or ""}
        e.update(kw)
        return at, e

    def whole(kind, box, at):
        texts = [squash(n["text"]) for n in box[1]]
        one = texts[0] if len(texts) == 1 else ""
        kw = {} if len(texts) == 1 else {"texts": texts}
        return entry(kind, box[1][0], at, before=one if kind == "removed" else "",
                     after=one if kind == "added" else "", **kw)

    out = []

    def rows_in(b_rows, a_rows, at_end):
        gone, came = [], []
        sm = difflib.SequenceMatcher(None, [line(n) for n in b_rows], [line(n) for n in a_rows], autojunk=False)
        for op, i1, i2, j1, j2 in sm.get_opcodes():
            if op == "equal":
                for k in range(i2 - i1):
                    b, a = b_rows[i1 + k], a_rows[j1 + k]
                    paired.append((b, a))
                    if bool(b.get("hidden")) != bool(a.get("hidden")):
                        out.append(entry("visibility", a, apos[a["id"]], text=squash(a["text"]),
                                         before="hidden" if b.get("hidden") else "shown",
                                         after="hidden" if a.get("hidden") else "shown"))
                continue
            nxt = apos[a_rows[j1]["id"]] if j1 < len(a_rows) else at_end
            gone += [(nxt - 0.5 + k / 1e4, b_rows[i]) for k, i in enumerate(range(i1, i2))]
            came += [a_rows[j] for j in range(j1, j2)]
        for at_b, b in list(gone):              # the same text in another place
            hit = next((a for a in came if line(a) == line(b)), None)
            if hit:
                gone.remove((at_b, b))
                came.remove(hit)
                out.append(entry("moved", hit, apos[hit["id"]], before=place(b, rb), after=place(hit, ra),
                                 text=squash(hit["text"])))
        pairs = _pairs(len(gone), len(came), lambda i, j: (gone[i][1]["type"] == came[j]["type"]) * max(
            _ratio(squash(gone[i][1]["text"]), squash(came[j]["text"])),
            0.5 * (_box(gone[i][1]["id"]).count(">") == _box(came[j]["id"]).count(">")
                   and gone[i][1]["id"].rsplit(">", 1)[-1] == came[j]["id"].rsplit(">", 1)[-1])))
        for i, j in pairs:                      # another text in the same place, or a text edited
            b, a = gone[i][1], came[j]
            paired.append((b, a))
            out.append(entry("text_changed", a, apos[a["id"]], before=squash(b["text"]), after=squash(a["text"])))
        used_b, used_a = {i for i, _ in pairs}, {j for _, j in pairs}
        gone = [g for i, g in enumerate(gone) if i not in used_b]
        came = [c for j, c in enumerate(came) if j not in used_a]
        out.extend(entry("removed", b, at, before=squash(b["text"]), after="") for at, b in gone)
        out.extend(entry("added", a, apos[a["id"]], before="", after=squash(a["text"])) for a in came)

    bb, ab = boxes(rb), boxes(ra)
    sm = difflib.SequenceMatcher(None, [bline(x) for x in bb], [bline(x) for x in ab], autojunk=False)
    gone, came = [], []
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == "equal":
            for k in range(i2 - i1):
                rows_in(bb[i1 + k][1], ab[j1 + k][1], len(ra))
            continue
        bs, as_ = list(range(i1, i2)), list(range(j1, j2))
        if op == "replace":                     # the landmarks most alike, in order, are the same one edited
            texts_b = [[line(n) for n in bb[i][1]] for i in bs]
            texts_a = [[line(n) for n in ab[j][1]] for j in as_]
            pairs = _pairs(len(bs), len(as_), lambda x, y: (shape(bb[bs[x]][0]) == shape(ab[as_[y]][0])) * max(
                _ratio(texts_b[x], texts_a[y]), _ratio("\n".join(texts_b[x]), "\n".join(texts_a[y]))))
            for x, y in pairs:
                rows_in(bb[bs[x]][1], ab[as_[y]][1], apos[ab[as_[y]][1][-1]["id"]] + 1)
            bs = [i for k, i in enumerate(bs) if k not in {x for x, _ in pairs}]
            as_ = [j for k, j in enumerate(as_) if k not in {y for _, y in pairs}]
        nxt = apos[ab[j1][1][0]["id"]] if j1 < len(ab) else len(ra)
        gone += [(nxt - 0.5 + k / 1e4, bb[i]) for k, i in enumerate(bs)]
        came += [ab[j] for j in as_]
    for at_b, b in list(gone):                  # a whole landmark in another place
        hit = next((a for a in came if bline(a) == bline(b)), None)
        if hit:
            gone.remove((at_b, b))
            came.remove(hit)
            first = hit[1][0]
            out.append(entry("moved", first, apos[first["id"]], before=_landmarks(b[0]) or "page",
                             after=_landmarks(hit[0]) or "page", texts=[squash(n["text"]) for n in hit[1]]))
    out.extend(whole("removed", b, at) for at, b in gone)
    out.extend(whole("added", a, apos[a[1][0]["id"]]) for a in came)
    back = {a["id"]: b for b, a in paired}      # found again, but out of its order among the others: moved
    keep = _lcs_keep(sorted(back, key=lambda x: bpos[back[x]["id"]]), sorted(back, key=apos.get))
    for aid in sorted(set(back) - keep, key=apos.get):
        a = ra[apos[aid]]
        out.append(entry("moved", a, apos[aid], before=place(back[aid], rb), after=place(a, ra),
                         text=squash(a["text"])))
    out.sort(key=lambda p: (p[0], KINDS.index(p[1]["kind"])))
    return [e for _, e in out]


def quotes(changes, page_text):
    """Each change's `quotes`: the requirements items whose text holds its old or new text — a quote, never a match
    by meaning (change_sync.items reads the page)."""
    import change_sync as cs
    try:
        its, _ = cs.items(page_text)
    except cs.Bad as e:
        raise Bad("--page: %s" % e)
    live = {k: cs.norm(v["text"]) for k, v in its.items() if not v["struck"]}
    for c in changes:
        hits, side_t = [], "before" if c["kind"] == "removed" else "after"
        cands = [("before", c["before"]), ("after", c["after"])] if c["kind"] in ("text_changed", "added", "removed") else []
        cands += [("after", c["text"])] if c.get("text") else []
        cands += [(side_t, t) for t in c.get("texts") or []]
        for side, t in cands:
            t = cs.norm(t or "")
            if len(t) < 3:
                continue
            for k in sorted(live, key=cs._order):
                if t in live[k] and not any(h["item"] == k and h["of"] == side for h in hits):
                    hits.append({"item": k, "of": side})
        c["quotes"] = hits
    return changes


def cmd_diff(a):
    source, key, node, now, _, url = target(a)
    page = read_file(a.page, "--page") if a.page else None
    path = a.before or snap_path(store_dir(a.store), key, node)
    findings = ["weak_ids"] if source in ("code", "render") else []
    if len(now) < 2:
        result(result="blocked", findings=["empty_frame"] + findings, changes=[], nodes=len(now))
        return 0
    if not os.path.exists(path):
        result(result="first", findings=findings, changes=[], nodes=len(now), snapshot=None)
        return 0
    snap = load_snapshot(path)
    if snap.get("file_key") != key or snap.get("node_id") != node:
        result(result="blocked", findings=["frame_mismatch"] + findings, changes=[], snapshot=path)
        return 0
    if snap["source"] != source:
        result(result="blocked", findings=["source_differs"] + findings, changes=[], snapshot=path,
               snapshot_source=snap["source"], source=source)
        return 0
    changes = diff_render(snap["nodes"], now, url) if source == "render" else diff(snap["nodes"], now, key)
    if page is not None:
        changes = quotes(changes, page)
    real = [c for c in changes if not c.get("minor")]
    counts = {k: sum(1 for c in changes if c["kind"] == k) for k in KINDS if any(c["kind"] == k for c in changes)}
    result(result="changed" if real else "same", findings=findings, changes=changes, counts=counts,
           snapshot=path, taken=snap.get("taken"), frame=now[0]["name"], nodes=len(now))
    return 0


# ------------------------------------------------------------------ schema and check 36
def cmd_schema(_a):
    result(schema=SCHEMA, sources=list(SOURCES), kinds=list(KINDS), minor=list(MINOR), results=list(RESULTS),
           findings=list(FINDINGS), commands=list(COMMANDS), field=FIELD)
    return 0


def check_protocol(root):
    """Errors for validate-consistency.sh check 36 — the protocol's §12 tables and this script agree, and the skills
    that take or read a snapshot cite it."""
    errs, texts = [], {}
    cites = ("skills/requirements-creator/SKILL.md", "skills/design-bridge/SKILL.md")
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
        if rel in texts and "design_snapshot.py" not in texts[rel]:
            errs.append("%s does not name scripts/design_snapshot.py" % rel)
    sec = nt.section(proto, "12. The design snapshot")
    if not sec:
        return errs + ["change-sync-protocol.md has no §12 «The design snapshot»"]
    for header, names, what in ((r"\| Source \| What \|", SOURCES, "SOURCES"),
                                (r"\| Design change \| What \|", KINDS, "KINDS"),
                                (r"\| Design result \| What \|", RESULTS, "RESULTS"),
                                (r"\| Design finding \| What \|", FINDINGS, "FINDINGS"),
                                (r"\| Design command \| What \|", COMMANDS, "COMMANDS")):
        rows = [(nt.cmd_name(r[0]) if what == "COMMANDS" else (nt.tick(r[0]) or "?"))
                for r in nt.table_after(sec, header)]
        if rows != list(names):
            errs.append("change-sync-protocol.md §12: %s ≠ design_snapshot.py %s %s" % (
                "|".join(rows) or "(no table)", what, "|".join(names)))
    if "`%s`" % FIELD not in sec:
        errs.append("change-sync-protocol.md §12 does not name the note's field `%s`" % FIELD)
    return errs


def main(argv=None):
    ap = argparse.ArgumentParser(prog="design_snapshot.py", description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("snapshot", "diff"):
        p = sub.add_parser(name)
        p.add_argument("--file-key")
        p.add_argument("--node")
        p.add_argument("--rows")
        p.add_argument("--code")
        p.add_argument("--artifact")
        p.add_argument("--state")
        p.add_argument("--render")
        p.add_argument("--store")
        if name == "snapshot":
            p.add_argument("--note")
        else:
            p.add_argument("--before")
            p.add_argument("--page")
    sub.add_parser("schema")
    try:
        a = ap.parse_args(argv)
    except SystemExit as e:
        return 2 if e.code else 0
    try:
        return {"snapshot": cmd_snapshot, "diff": cmd_diff, "schema": cmd_schema}[a.cmd](a)
    except Bad as e:
        result(ok=False, error=str(e))
        return 2


if __name__ == "__main__":
    sys.exit(main())
