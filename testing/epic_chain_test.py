#!/usr/bin/env python3
"""TC-epic-4190 — scripts/epic_chain.py, the epic chain's planner (v4.19.0, references/epic-chain-protocol.md).

Fictional «Zorg» states (project PROJ, testing/fixtures/epic-chain/) in a temp folder:
- plan, the five states: nothing → create the Epic, the page, the link (the page titled with `$epic_key`); only the
  Epic → the page with its key, the missing quarter label as the whole list; only the page → the Epic, the page renamed
  to the convention and linked; both, unlinked → the link and the page's missing label only; both, linked, the same
  draft → nothing;
- ambiguous: two Epics or two pages of the name, or a recorded key that is gone → no write at all;
- the second run: the same draft fingerprint → no page update; another draft → `content`; a page edited by hand since
  the record → `page_edited` and the update held; a non-Epic of the same name is never taken; a page whose title by
  the convention names an Epic finds that Epic; links by URL or by page id;
- findings: no quarter, a bad quarter, no goal, a name drift, another project; the goal becomes the Epic's parent;
- record: only the field `epic_chain` changes, every other byte stays (LF and CRLF), a second record replaces it;
- input: a title, a summary or a label is read from the state file only; a state that is not JSON, a key that is not a
  key and a multi-line name are refused with exit 2;
- the team's way (v4.26.1): a tag in brackets before a summary and an area segment in a title are the same name — the
  existing pair is found and linked, never a second one, and a title by the convention is never renamed to drop the
  segment; a similar name only (one holds the other as whole words) stops the run with the candidates, the PM's
  `confirmed_new` lets the creation go on with the doubt still shown;
- schema: check 33's check_protocol is clean on the tree and names a drift.
Stdlib only; run from the repo root:

  env -u GROW_PM_CONTEXT_PATH -u GROW_PM_PROVIDER_PATHS python3 testing/epic_chain_test.py
"""
import json, os, re, shutil, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, "scripts", "epic_chain.py")
FIX = os.path.join(ROOT, "testing", "fixtures", "epic-chain")
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import epic_chain  # noqa: E402

fails = 0


def check(name, cond, detail=""):
    global fails
    fails += not cond
    print(("✅" if cond else "❌"), name, ("" if cond else "-> " + str(detail)[:900]))


TMP = tempfile.mkdtemp(prefix="epic-chain-")


def run(*args):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GROW_PM_")}
    env["HOME"] = TMP
    p = subprocess.run([sys.executable, SCRIPT] + list(args), capture_output=True, text=True, env=env)
    res = {}
    for line in p.stdout.splitlines():
        if line.startswith("EPIC_RESULT "):
            res = json.loads(line[len("EPIC_RESULT "):])
    return p.returncode, res, p


def state(**kw):
    st = {"project": "PROJ", "name": "Zorg payments", "quarter": "q1-2027", "goal": "PROJ-10", "jira": [], "pages": []}
    st.update(kw)
    path = os.path.join(TMP, "state-%d.json" % len(os.listdir(TMP)))
    with open(path, "w", encoding="utf-8") as f:
        json.dump(st, f, ensure_ascii=False)
    return path


def note_copy(name="note-zorg-payments.md", crlf=False):
    dst = os.path.join(TMP, "note-%d.md" % len(os.listdir(TMP)))
    with open(os.path.join(FIX, name), encoding="utf-8") as f:
        text = f.read()
    with open(dst, "w", encoding="utf-8", newline="") as f:
        f.write(text.replace("\n", "\r\n") if crlf else text)
    return dst


DRAFT = os.path.join(FIX, "draft-zorg-payments.md")
EPIC = {"key": "PROJ-1234", "summary": "Zorg payments", "issuetype": "Epic", "labels": ["payments"], "links": []}
PAGE = {"id": "5001", "title": "Epic - PROJ-1234 - Zorg payments", "url": "https://zorg.example/wiki/spaces/ZRG/pages/5001/x",
        "labels": ["epic"], "version": 3, "jira_keys": ["PROJ-1234"]}


def ops(res):
    return [a["op"] for a in res.get("actions", [])]


def kinds(res):
    return sorted(f["kind"] for f in res.get("findings", []))


def act(res, op):
    return next((a for a in res.get("actions", []) if a["op"] == op), {})


# ------------------------------------------------------------------ the five states
rc, r, p = run("plan", "--state", state(), "--draft", DRAFT)
check("none: exit 0, state none", rc == 0 and r.get("state") == "none", p.stdout + p.stderr)
check("none: Epic, page, link — in that order", ops(r) == ["create_epic", "create_page", "link_issue_to_page"], ops(r))
ce = act(r, "create_epic")["inputs"] if act(r, "create_epic") else {}
check("none: the Epic's inputs — Epic type, the quarter label, the goal as parent",
      ce == {"projectKey": "PROJ", "summary": "Zorg payments", "issueType": "Epic", "labels": ["q1-2027"],
             "parent": "PROJ-10"}, ce)
check("none: the page is titled with the key to come", act(r, "create_page").get("title") == "Epic - $epic_key - Zorg payments"
      and act(r, "create_page").get("labels") == ["epic", "q1-2027"], act(r, "create_page"))
check("none: the draft's fingerprint goes with the page", len(act(r, "create_page").get("draft_sha") or "") == 64)

rc, r, _ = run("plan", "--state", state(jira=[EPIC]), "--draft", DRAFT)
check("jira_only: the page with the Epic's key, the labels as the whole list",
      r.get("state") == "jira_only" and ops(r) == ["edit_epic_labels", "create_page", "link_issue_to_page"]
      and act(r, "edit_epic_labels").get("labels") == ["payments", "q1-2027"]
      and act(r, "create_page").get("title") == "Epic - PROJ-1234 - Zorg payments", r)

off = dict(PAGE, title="Zorg payments", jira_keys=[], id="5002", url="")
rc, r, _ = run("plan", "--state", state(pages=[off]), "--draft", DRAFT)
up = act(r, "update_page")
check("page_only: the Epic, the page renamed and linked, its quarter label added",
      r.get("state") == "page_only" and ops(r) == ["create_epic", "update_page", "add_page_labels", "link_issue_to_page"]
      and up.get("reasons") == ["title", "link", "content"] and up.get("title") == "Epic - $epic_key - Zorg payments"
      and act(r, "add_page_labels").get("labels") == ["q1-2027"], r)
check("page_only: a page off the convention is named", "off_convention" in kinds(r), kinds(r))

rc, r, _ = run("plan", "--state", state(jira=[dict(EPIC, labels=["q1-2027"])], pages=[PAGE]))
check("unlinked: the link and the missing label only — no draft, no page update",
      r.get("state") == "unlinked" and ops(r) == ["add_page_labels", "link_issue_to_page"], r)

linked_epic = dict(EPIC, labels=["q1-2027"], links=[PAGE["url"]])
linked_page = dict(PAGE, labels=["epic", "q1-2027"])
note = note_copy()
rc, r, _ = run("record", "--note", note, "--key", "PROJ-1234", "--page-id", "5001", "--version", "3", "--draft", DRAFT)
check("record: exit 0", rc == 0 and r.get("ok"), r)
rc, r, _ = run("plan", "--state", state(jira=[linked_epic], pages=[linked_page]), "--note", note, "--draft", DRAFT)
check("linked + the same draft: nothing to write", r.get("state") == "linked" and ops(r) == [], r)

# ------------------------------------------------------------------ links by id
by_id = dict(linked_epic, links=["https://zorg.example/wiki/pages/viewpage.action?pageId=5001"])
rc, r, _ = run("plan", "--state", state(jira=[by_id], pages=[linked_page]), "--note", note)
check("a link by the page's id counts", ops(r) == [], r)
other = dict(linked_epic, links=["https://zorg.example/wiki/spaces/ZRG/pages/50012/x"])
rc, r, _ = run("plan", "--state", state(jira=[other], pages=[linked_page]), "--note", note)
check("another page's id does not", ops(r) == ["link_issue_to_page"], r)

# ------------------------------------------------------------------ the second run
draft2 = os.path.join(TMP, "draft2.md")
with open(DRAFT, encoding="utf-8") as f:
    t = f.read()
with open(draft2, "w", encoding="utf-8", newline="") as f:
    f.write(t.replace("\n", "\r\n") + "  \n\n")
rc, r, _ = run("plan", "--state", state(jira=[linked_epic], pages=[linked_page]), "--note", note, "--draft", draft2)
check("the same draft with CRLF and trailing blanks: the same fingerprint", ops(r) == [], r)
with open(draft2, "w", encoding="utf-8") as f:
    f.write(t + "\n- PROJ-1234.3 — refunds\n")
rc, r, _ = run("plan", "--state", state(jira=[linked_epic], pages=[linked_page]), "--note", note, "--draft", draft2)
check("another draft: a new version of the page", ops(r) == ["update_page"] and act(r, "update_page")["reasons"] == ["content"]
      and act(r, "update_page")["hold"] is False, r)
rc, r, _ = run("plan", "--state", state(jira=[linked_epic], pages=[dict(linked_page, version=5)]), "--note", note,
               "--draft", draft2)
check("a page edited by hand since the record: page_edited, the update held",
      "page_edited" in kinds(r) and act(r, "update_page").get("hold") is True, r)

# ------------------------------------------------------------------ ambiguous, never a guess
rc, r, _ = run("plan", "--state", state(jira=[EPIC, dict(EPIC, key="PROJ-1300")]), "--draft", DRAFT)
check("two Epics of the name: ambiguous, no write", r.get("state") == "ambiguous" and ops(r) == []
      and "ambiguous_jira" in kinds(r), r)
rc, r, _ = run("plan", "--state", state(jira=[EPIC], pages=[PAGE, dict(PAGE, id="5009")]))
check("two pages with the key: ambiguous, no write", r.get("state") == "ambiguous" and ops(r) == []
      and "ambiguous_page" in kinds(r), r)
rc, r, _ = run("plan", "--state", state(jira=[EPIC], pages=[dict(PAGE, title="Epic - PROJ-999 - Zorg payments",
                                                                 jira_keys=["PROJ-999"])]))
check("a page of the name that names another Epic: ambiguous, no second page",
      r.get("state") == "ambiguous" and ops(r) == [] and "ambiguous_page" in kinds(r), r)
rc, r, _ = run("plan", "--state", state(jira=[]), "--note", note, "--draft", DRAFT)
check("a recorded Epic that is gone: no second Epic", r.get("state") == "ambiguous" and ops(r) == []
      and "recorded_gone" in kinds(r), r)

# ------------------------------------------------------------------ matching
story = dict(EPIC, key="PROJ-1240", issuetype="Story")
rc, r, _ = run("plan", "--state", state(jira=[story]))
check("a Story of the same name is never the Epic", r.get("state") == "none" and "not_epic" in kinds(r), r)
named = dict(EPIC, key="PROJ-1250", summary="Payments for Zorg")
rc, r, _ = run("plan", "--state", state(jira=[named], pages=[dict(PAGE, id="5003", title="Epic - PROJ-1250 - Zorg payments",
                                                                 jira_keys=["PROJ-1250"])]))
check("a page by the convention names its Epic: that Epic, with a name drift",
      r.get("epic_key") == "PROJ-1250" and "create_epic" not in ops(r) and "name_drift" in kinds(r), r)

# ------------------------------------------------------------------ findings
rc, r, _ = run("plan", "--state", state(quarter="", goal=""))
check("no quarter and no goal are named, the Epic carries neither",
      kinds(r) == ["no_goal", "no_quarter"] and "labels" not in act(r, "create_epic")["inputs"]
      and "parent" not in act(r, "create_epic")["inputs"], r)
rc, r, _ = run("plan", "--state", state(quarter="Q1 2027", goal="Conversion"))
check("a bad quarter and a goal that is not a key are named, never sent",
      "bad_quarter" in kinds(r) and "bad_goal" in kinds(r) and act(r, "create_epic")["inputs"].keys() ==
      {"projectKey", "summary", "issueType"}, r)
rc, r, _ = run("plan", "--state", state(jira=[dict(EPIC, key="ZRG-7")]))
check("an Epic of another project is named", "other_project" in kinds(r), r)

# ------------------------------------------------------------------ record keeps the note
for crlf in (False, True):
    n = note_copy(crlf=crlf)
    with open(n, encoding="utf-8", newline="") as f:
        before = f.read()
    run("record", "--note", n, "--key", "PROJ-1234", "--page-id", "5001", "--version", "3", "--draft", DRAFT)
    rc, r, _ = run("record", "--note", n, "--key", "PROJ-1234", "--page-id", "5001", "--version", "4", "--keep-sha")
    with open(n, encoding="utf-8", newline="") as f:
        after = f.read()
    stripped = re.sub(r"epic_chain:\r?\n(?:  .*\r?\n)+", "", after)
    check("record (%s): only epic_chain changed, replaced not added" % ("CRLF" if crlf else "LF"),
          stripped == before and after.count("epic_chain:") == 1 and "page_version: 4" in after
          and 'draft_sha: "' in after and (("\r\n" in after) == crlf), after)
rec = epic_chain.read_record(n)
check("read_record: the fields come back", rec.get("epic_key") == "PROJ-1234" and rec.get("confluence_page_id") == "5001"
      and rec.get("page_version") == 4 and len(rec.get("draft_sha", "")) == 64, rec)

# ------------------------------------------------------------------ links not readable, a broken chain
rc, r, _ = run("plan", "--state", state(jira=[dict(linked_epic, links=[])], pages=[linked_page]), "--note", note)
check("links not read, the chain recorded this pair: no second link", ops(r) == [], r)
rc, r, _ = run("plan", "--state", state(jira=[dict(linked_epic, links=[])], pages=[dict(linked_page, id="5010")]),
               "--note", note_copy())
check("links not read, nothing recorded: the link is planned", ops(r) == ["link_issue_to_page"], r)
half = note_copy()
rc, r, _ = run("record", "--note", half, "--key", "PROJ-1234")
check("record with the key alone (a chain broken after the Epic)", rc == 0 and "confluence_page_id" not in r, r)
rc, r, _ = run("plan", "--state", state(jira=[EPIC]), "--note", half, "--draft", DRAFT)
check("…the next run is jira_only, never a second Epic", r.get("state") == "jira_only" and "create_epic" not in ops(r), r)
check("record: --page-id without --version is refused",
      run("record", "--note", note_copy(), "--key", "PROJ-1", "--page-id", "5001")[0] == 2)

# ------------------------------------------------------------------ input refused
bad = os.path.join(TMP, "bad.json")
with open(bad, "w") as f:
    f.write("{not json")
check("a state that is not JSON: exit 2", run("plan", "--state", bad)[0] == 2)
check("a key that is not a key: exit 2", run("plan", "--state", state(jira=[dict(EPIC, key="proj 1; rm")]))[0] == 2)
check("a multi-line name: exit 2", run("plan", "--state", state(name="Zorg\npayments"))[0] == 2)
check("record with a bad page id: exit 2",
      run("record", "--note", note_copy(), "--key", "PROJ-1", "--page-id", "x1", "--version", "1")[0] == 2)

# ------------------------------------------------------------------ the team's way of naming (v4.26.1)
tagged = dict(EPIC, summary="[TEAM] Zorg payments", labels=["q1-2027"],
              links=["https://zorg.example/wiki/pages/viewpage.action?pageId=5001"])
area = dict(PAGE, title="Epic - PROJ-1234 - Checkout - Zorg payments", labels=["epic", "q1-2027"])
rc, r, _ = run("plan", "--state", state(jira=[tagged], pages=[area]))
check("a team's tag and an area segment: the pair is found, linked, nothing to write — no second Epic, no rename",
      r.get("state") == "linked" and ops(r) == [] and "name_drift" not in kinds(r), r)
rc, r, _ = run("plan", "--state", state(jira=[dict(tagged, links=[])], pages=[area]))
up = act(r, "update_page")
check("…unlinked: only the link, named by the page's own title; no rename",
      r.get("state") == "unlinked" and ops(r) == ["link_issue_to_page"]
      and act(r, "link_issue_to_page").get("title") == "Epic - PROJ-1234 - Checkout - Zorg payments" and not up, r)
rc, r, _ = run("plan", "--state", state(jira=[tagged], pages=[dict(area, jira_keys=[])]), "--draft", DRAFT)
up = act(r, "update_page")
check("…an update for the link keeps the page's own title",
      up.get("reasons") == ["link", "content"] and up.get("title") == "Epic - PROJ-1234 - Checkout - Zorg payments", up)
rc, r, _ = run("plan", "--state", state(name="Checkout - Zorg payments", jira=[tagged], pages=[area]))
check("the name with the area segment finds the tagged Epic too", r.get("state") == "linked" and ops(r) == [], r)
drift = dict(area, title="Epic - PROJ-1234 - Checkout - Zorg payments: the flow")
rc, r, _ = run("plan", "--state", state(jira=[tagged], pages=[drift]))
check("a page by the convention whose name drifted: name_drift shown, never renamed by the plan",
      r.get("state") == "linked" and ops(r) == [] and "name_drift" in kinds(r), r)

near = dict(EPIC, key="PROJ-77", summary="[TEAM] Zorg payments for sellers", labels=[], links=[])
rc, r, _ = run("plan", "--state", state(jira=[near]), "--draft", DRAFT)
sim = [f for f in r.get("findings", []) if f["kind"] == "similar_name"]
check("an Epic of a similar name only: ambiguous, no write, the candidate named",
      r.get("state") == "ambiguous" and ops(r) == [] and sim and sim[0].get("candidates") == ["PROJ-77"], r)
near_page = dict(PAGE, id="6001", title="Epic - PROJ-77 - Zorg payments for sellers", jira_keys=["PROJ-77"])
rc, r, _ = run("plan", "--state", state(pages=[near_page]), "--draft", DRAFT)
check("a page of a similar name only: ambiguous, no write", r.get("state") == "ambiguous" and ops(r) == [], r)
rc, r, _ = run("plan", "--state", state(jira=[near], confirmed_new=True), "--draft", DRAFT)
check("the PM's «це новий»: the creation is planned, the similar Epic still shown",
      r.get("state") == "none" and ops(r) == ["create_epic", "create_page", "link_issue_to_page"]
      and "similar_name" in kinds(r), r)
short = dict(EPIC, key="PROJ-78", summary="Zorg", labels=[], links=[])
rc, r, _ = run("plan", "--state", state(jira=[short]), "--draft", DRAFT)
check("a short name is never «similar» by containment", r.get("state") == "none" and "similar_name" not in kinds(r), r)
part = dict(EPIC, key="PROJ-79", summary="Zorg paymentsx", labels=[], links=[])
rc, r, _ = run("plan", "--state", state(jira=[part]), "--draft", DRAFT)
check("…and only whole words count", "similar_name" not in kinds(r), r)

# ------------------------------------------------------------------ schema
errs = epic_chain.check_protocol(ROOT)
check("check_protocol: clean on the tree", errs == [], errs)
orig = epic_chain.FINDINGS
epic_chain.FINDINGS = orig + ("extra",)
check("check_protocol: a finding the protocol lacks is named", any("FINDINGS" in e for e in epic_chain.check_protocol(ROOT)))
epic_chain.FINDINGS = orig

shutil.rmtree(TMP, ignore_errors=True)
print("\n%s — %d failed" % ("GREEN ✅" if not fails else "RED ❌", fails))
sys.exit(1 if fails else 0)
