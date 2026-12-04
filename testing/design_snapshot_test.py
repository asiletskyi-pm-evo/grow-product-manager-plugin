#!/usr/bin/env python3
"""TC-design-4250 — scripts/design_snapshot.py, what changed in a Figma frame since it was seen (v4.25.0,
references/change-sync-protocol.md §12).

Fictional «Zorg» screen «Збережені картки» (testing/fixtures/design-snapshot/), as the read-only Figma script and
get_design_context gave it on a test file, before and after the edits the measurement made (2026-12-04): the title's
text, an instance's label, an instance's number, a layer moved and renamed, a text removed, a text added.
- rows: no snapshot → `first`; the same frame → `same`; the edits → three `text_changed`, one `moved`, one `renamed`
  (minor), one `removed`, one `added`, in the frame's order, each with its link (an instance's layer opens its
  instance); with the page the items that quote the old or the new text, never a match by meaning;
- a layer deleted and made again as it was → `recreated`, minor, the result `same`; hidden → `visibility`; another
  component → `swapped`; into another parent → `moved`;
- code: the same edits from get_design_context; an instance's texts are its props, its id its place → `weak_ids`; a
  text element that only shows a prop is not a text; the link of an instance's text opens the frame;
- blocked: a snapshot of the other source → `source_differs`; another frame → `frame_mismatch`; a frame with nothing
  in it → `empty_frame`;
- snapshot: the file per frame, the one before kept as `.prev.json`, `unchanged` when the frame did not change; with
  `--note` the frame's line in `design_frames`, every other byte of the note kept (LF and CRLF), the line replaced
  for the same frame;
- input: a file that is not JSON, a node id that is not one, a frame not in the rows, both sources or none, a file key
  that is not one → exit 2;
- schema: check 36's check_protocol is clean on the tree and names a drift.
Stdlib only; run from the repo root:

  env -u GROW_PM_CONTEXT_PATH -u GROW_PM_PROVIDER_PATHS python3 testing/design_snapshot_test.py
"""
import copy, json, os, shutil, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, "scripts", "design_snapshot.py")
FIX = os.path.join(ROOT, "testing", "fixtures", "design-snapshot")
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import design_snapshot  # noqa: E402

KEY = "ZorgTestFile0000000000aa"
fails = 0


def check(name, cond, detail=""):
    global fails
    fails += not cond
    print(("✅" if cond else "❌"), name, ("" if cond else "-> " + str(detail)[:900]))


TMP = tempfile.mkdtemp(prefix="design-snapshot-")


def run(*args):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GROW_PM_")}
    env["HOME"] = TMP
    p = subprocess.run([sys.executable, SCRIPT] + list(args), capture_output=True, text=True, env=env)
    res = {}
    for line in p.stdout.splitlines():
        if line.startswith("DESIGN_RESULT "):
            res = json.loads(line[len("DESIGN_RESULT "):])
    return p.returncode, res, p.stdout + p.stderr


def fx(name):
    return os.path.join(FIX, name)


def write(name, obj):
    path = os.path.join(TMP, name)
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(obj if isinstance(obj, str) else json.dumps(obj, ensure_ascii=False))
    return path


with open(fx("rows-before.json"), encoding="utf-8") as f:
    BEFORE = json.load(f)
PAGE = fx("page.md")


def store(name):
    return os.path.join(TMP, name)


def kinds(res):
    return [(c["kind"], c["id"]) for c in res.get("changes", [])]


# ------------------------------------------------------------------ rows: first, same, the edits
S = store("s1")
rc, res, out = run("diff", "--file-key", KEY, "--node", "1:7", "--rows", fx("rows-before.json"), "--store", S)
check("rows: no snapshot yet → first, nothing written", rc == 0 and res.get("result") == "first"
      and not os.path.exists(os.path.join(S, KEY)), out)
rc, res, out = run("snapshot", "--file-key", KEY, "--node", "1:7", "--rows", fx("rows-before.json"), "--store", S)
snap = os.path.join(S, KEY, "1-7.json")
check("snapshot: one file per frame, 12 nodes, 8 texts", rc == 0 and res.get("path") == snap and res.get("nodes") == 12
      and res.get("texts") == 8 and res.get("source") == "plugin" and os.path.exists(snap), out)
rc, res, out = run("diff", "--file-key", KEY, "--node", "1-7", "--rows", fx("rows-before.json"), "--store", S)
check("rows: the same frame → same, no change (a node id with a dash reads)", rc == 0 and res.get("result") == "same"
      and res.get("changes") == [], out)
rc, res, out = run("diff", "--file-key", KEY, "--node", "1:7", "--rows", fx("rows-after.json"), "--store", S,
                   "--page", PAGE)
want = [("text_changed", "1:8"), ("moved", "1:15"), ("renamed", "1:15"), ("text_changed", "I1:12;1:5"),
        ("text_changed", "I1:16;1:3"), ("removed", "1:18"), ("added", "2:7")]
check("rows: the edits in the frame's order", res.get("result") == "changed" and kinds(res) == want, kinds(res))
ch = {(c["kind"], c["id"]): c for c in res.get("changes", [])}
c = ch.get(("text_changed", "I1:16;1:3"), {})
check("an instance's label: before → after, its path, the link opens the instance",
      c.get("before") == "Оплатити" and c.get("after") == "Оплатити карткою" and c.get("path") == "Button › Label"
      and c.get("link") == "https://www.figma.com/design/%s/?node-id=1-16" % KEY, c)
check("the page: the items that quote the old text", c.get("quotes") == [{"item": "FR-4", "of": "before"}], c)
c = ch.get(("removed", "1:18"), {})
check("removed: its text, FR-5 and AC-2 quote it", c.get("before") == "Картку не збережено. Спробуйте ще раз."
      and [q["item"] for q in c.get("quotes", [])] == ["FR-5", "AC-2"], c)
c = ch.get(("moved", "1:15"), {})
check("moved: the place before and after, FR-3 quotes its text", c.get("before") == "frame, 4/6"
      and c.get("after") == "frame, 2/6" and c.get("quotes") == [{"item": "FR-3", "of": "after"}], c)
check("renamed is minor; the number of a card quotes nothing", ch.get(("renamed", "1:15"), {}).get("minor") is True
      and ch.get(("text_changed", "I1:12;1:5"), {}).get("quotes") == [], ch.get(("renamed", "1:15")))
check("the counts", res.get("counts") == {"text_changed": 3, "added": 1, "removed": 1, "moved": 1, "renamed": 1},
      res.get("counts"))
check("diff writes nothing", not os.path.exists(os.path.join(S, KEY, "1-7.prev.json")))
rc, res, out = run("diff", "--file-key", KEY, "--node", "1:7", "--rows", fx("rows-after.json"), "--store", S)
check("without --page: no quotes key", all("quotes" not in c for c in res.get("changes", [])), res)

rc, res, out = run("snapshot", "--file-key", KEY, "--node", "1:7", "--rows", fx("rows-after.json"), "--store", S)
check("a new snapshot: the one before kept as .prev.json", rc == 0 and res.get("unchanged") is False
      and os.path.exists(os.path.join(S, KEY, "1-7.prev.json")), out)
rc, res, out = run("snapshot", "--file-key", KEY, "--node", "1:7", "--rows", fx("rows-after.json"), "--store", S)
check("the same frame again: unchanged", rc == 0 and res.get("unchanged") is True, out)
rc, res, out = run("diff", "--file-key", KEY, "--node", "1:7", "--rows", fx("rows-after.json"), "--store", S)
check("after the new snapshot: same", res.get("result") == "same", res)

# ------------------------------------------------------------------ the other kinds, on the diff itself
nodes = design_snapshot.from_rows(json.dumps(BEFORE), "1:7")
after = copy.deepcopy(nodes)
err = next(n for n in after if n["id"] == "1:18")
err["id"] = "3:1"                                     # deleted and made again, the same
d = design_snapshot.diff(nodes, after, KEY)
check("deleted and made again as it was → recreated, minor", [(c["kind"], c["id"], c.get("minor")) for c in d]
      == [("recreated", "3:1", True)], d)
after = copy.deepcopy(nodes)
next(n for n in after if n["id"] == "1:18")["hidden"] = True
next(n for n in after if n["id"] == "1:16")["component"] = "Button / secondary"
d = design_snapshot.diff(nodes, after, KEY)
check("hidden → visibility; another component → swapped", [(c["kind"], c["id"], c["before"], c["after"]) for c in d]
      == [("swapped", "1:16", "Button", "Button / secondary"), ("visibility", "1:18", "shown", "hidden")], d)
after = copy.deepcopy(nodes)
n15 = next(n for n in after if n["id"] == "1:15")
n15["parent"], n15["index"] = "1:9", 2
for n in after:
    if n["parent"] == "1:7" and n["index"] > 3:
        n["index"] -= 1
d = design_snapshot.diff(nodes, after, KEY)
check("into another parent → moved, nothing else", [(c["kind"], c["id"], c["after"]) for c in d]
      == [("moved", "1:15", "Card row, 3/3")], d)
d = design_snapshot.diff(nodes, [nodes[0]] + [n for n in nodes[1:] if n["id"] not in ("1:9", "I1:9;1:5", "I1:9;1:6")], KEY)
check("an instance removed: one change, its texts listed", [(c["kind"], c["id"], c.get("texts")) for c in d]
      == [("removed", "1:9", ["•••• 4242", "12/27"])], d)

# ------------------------------------------------------------------ code: the same edits from get_design_context
S = store("s2")
rc, res, out = run("snapshot", "--file-key", KEY, "--node", "1:7", "--code", fx("code-before.tsx"), "--store", S)
check("code: snapshot, 12 nodes, 8 texts, source code", rc == 0 and res.get("source") == "code"
      and res.get("nodes") == 12 and res.get("texts") == 8, out)
rc, res, out = run("diff", "--file-key", KEY, "--node", "1:7", "--code", fx("code-after.tsx"), "--store", S,
                   "--page", PAGE)
want = [("text_changed", "1:8"), ("text_changed", "CardRow#2.number"), ("text_changed", "Button#1.label"),
        ("removed", "1:18"), ("added", "2:7")]
check("code: the edits, an instance's texts by its props", kinds(res) == want and res.get("findings") == ["weak_ids"],
      (kinds(res), res.get("findings")))
c = next((c for c in res.get("changes", []) if c["id"] == "Button#1.label"), {})
check("code: an instance's text links the frame; FR-4 quotes it", c.get("link") ==
      "https://www.figma.com/design/%s/?node-id=1-7" % KEY and c.get("quotes") == [{"item": "FR-4", "of": "before"}], c)
c = next((c for c in res.get("changes", []) if c["id"] == "2:7"), {})
check("code: a {\" \"} literal joins the lines", c.get("after") == "Дані картки зберігає платіжний партнер", c)
code = ('export default function X() {\n  return (\n    <div data-node-id="5:1" data-name="F">\n'
        '      <p data-node-id="5:2">{label}</p>\n      <p data-node-id="5:3">Привіт &amp; бувай</p>\n'
        '    </div>\n  );\n}\n')
got = design_snapshot.from_code(code, "5:1")
check("code: a text that only shows a prop is not a text; entities read",
      [(n["id"], n.get("text")) for n in got] == [("5:1", None), ("5:3", "Привіт & бувай")], got)

# ------------------------------------------------------------------ blocked
rc, res, out = run("diff", "--file-key", KEY, "--node", "1:7", "--rows", fx("rows-after.json"), "--store", S)
check("a snapshot of the other source → blocked, source_differs", res.get("result") == "blocked"
      and res.get("findings") == ["source_differs"], res)
other = write("other.json", {"schema": "design-snapshot/1", "file_key": KEY, "node_id": "9:9", "source": "plugin",
                             "nodes": []})
rc, res, out = run("diff", "--file-key", KEY, "--node", "1:7", "--rows", fx("rows-after.json"), "--before", other)
check("another frame's snapshot → blocked, frame_mismatch", res.get("result") == "blocked"
      and res.get("findings") == ["frame_mismatch"], res)
only = write("only.json", [BEFORE[0]])
rc, res, out = run("diff", "--file-key", KEY, "--node", "1:7", "--rows", only, "--store", S)
check("a frame with nothing in it → blocked, empty_frame", res.get("result") == "blocked"
      and res.get("findings") == ["empty_frame"], res)

# ------------------------------------------------------------------ the note
for eol in ("\n", "\r\n"):
    body = eol.join(["---", "type: requirements", "feature: PROJ-1234.2", "---", "", "# Zorg", "текст", ""])
    note = write("note.md", body)
    rc, res, out = run("snapshot", "--file-key", KEY, "--node", "1:7", "--rows", fx("rows-before.json"),
                       "--store", store("s3"), "--note", note)
    rc2, res2, out2 = run("snapshot", "--file-key", KEY, "--node", "1:12", "--rows", fx("rows-before.json"),
                          "--store", store("s3"), "--note", note)
    rc3, res3, out3 = run("snapshot", "--file-key", KEY, "--node", "1:7", "--rows", fx("rows-after.json"),
                          "--store", store("s3"), "--note", note)
    with open(note, encoding="utf-8", newline="") as f:
        text = f.read()
    today = res.get("design_frames", [""])[0].split(" ")[-1]
    want = eol.join(["---", "type: requirements", "feature: PROJ-1234.2", "design_frames:",
                     '  - "%s 1:12 %s"' % (KEY, today), '  - "%s 1:7 %s"' % (KEY, today), "---", "", "# Zorg",
                     "текст", ""])
    check("note (%s): design_frames, one line per frame, every other byte kept" % ("CRLF" if eol == "\r\n" else "LF"),
          rc == rc2 == rc3 == 0 and text == want, repr(text))
check("a frame inside the rows can be its own snapshot", res2.get("nodes") == 3, res2)

broken = write("broken.json", {"schema": "design-snapshot/1", "file_key": KEY, "node_id": "1:7", "source": "plugin",
                                "nodes": [{"id": "1:7"}]})
rc, res, out = run("diff", "--file-key", KEY, "--node", "1:7", "--rows", fx("rows-after.json"), "--before", broken)
check("a snapshot whose nodes do not read → exit 2, take a new one", rc == 2 and "take a new one" in res.get("error", ""), out)
rc, res, out = run("snapshot", "--file-key", KEY, "--node", "1:7", "--rows", fx("rows-before.json"),
                   "--store", store("s5"), "--note", os.path.join(TMP, "no-such-note.md"))
check("a note that does not read: the snapshot kept, exit 1, one result line", rc == 1 and res.get("ok") is False
      and out.count("DESIGN_RESULT ") == 1 and os.path.exists(os.path.join(store("s5"), KEY, "1-7.json")), out)

# ------------------------------------------------------------------ input
bad = [("rows not JSON", ["--rows", write("x.json", "{nope")]),
       ("a node id that is not one", ["--rows", write("y.json", [{"id": "abc", "type": "FRAME", "name": "", "parent": None}])]),
       ("the frame not in the rows", ["--rows", write("z.json", BEFORE[1:])]),
       ("a TEXT without its text", ["--rows", write("t.json", [BEFORE[0], dict(BEFORE[1], text=None)])]),
       ("both sources", ["--rows", fx("rows-before.json"), "--code", fx("code-before.tsx")]),
       ("no source", [])]
for name, extra in bad:
    rc, res, out = run("diff", "--file-key", KEY, "--node", "1:7", "--store", store("s4"), *extra)
    check("input: %s → exit 2" % name, rc == 2 and res.get("ok") is False, out)
rc, res, out = run("snapshot", "--file-key", "short", "--node", "1:7", "--rows", fx("rows-before.json"))
check("input: a file key that is not one → exit 2", rc == 2, out)
rc, res, out = run("diff", "--file-key", KEY, "--node", "1:7;2", "--rows", fx("rows-before.json"))
check("input: --node that is not a frame id → exit 2", rc == 2, out)

# ------------------------------------------------------------------ schema and check 36
rc, res, out = run("schema")
check("schema: the kinds and the field", res.get("kinds") == list(design_snapshot.KINDS)
      and res.get("field") == "design_frames", res)
errs = design_snapshot.check_protocol(ROOT)
check("check 36 is clean on the tree", errs == [], errs)
saved = design_snapshot.KINDS
design_snapshot.KINDS = saved + ("resized",)
errs = design_snapshot.check_protocol(ROOT)
design_snapshot.KINDS = saved
check("check 36 names a drift", any("KINDS" in e for e in errs), errs)

shutil.rmtree(TMP, ignore_errors=True)
print("\n%s — %d failed" % ("GREEN" if not fails else "RED", fails))
sys.exit(1 if fails else 0)
