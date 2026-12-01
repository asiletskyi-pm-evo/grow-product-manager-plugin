#!/usr/bin/env python3
"""TC-ctx-4170-wiki — `ctx vault wiki` (scripts/ctx_wiki.py), the one writer of the distill mode (since v4.17.0).

A rows file of schema wiki-rows/1 over the fictional Zorg vault of testing/fixtures/audit/: a dry run lists the notes and
a code and writes nothing; `--apply --code` writes them — a note per entity in the folder with its text in the region
ctx:wiki, the facts with their source and day, two values of one attribute, period and basis as a CONFLICT line, a long
note opening with «Поточна картина», the open questions, `_index.md` «З чого почати» — and one journal line that `ctx
undo` takes back; a rerun rewrites only the region and keeps your text outside it; a note of yours with the same name is
never touched; rows that do not pass (a person, a path out of the folder, a source not listed) write nothing; the
audit reads what it wrote. Stdlib only; run from the repo root:

  env -u GROW_PM_CONTEXT_PATH -u GROW_PM_PROVIDER_PATHS python3 testing/ctx_wiki_test.py
"""
import copy, json, os, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "testing"))
from ctx_vaultenv import VaultEnv, read, write  # noqa: E402
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import ctx_wiki as cw  # noqa: E402
fails = 0


def check(name, cond, detail=""):
    global fails
    fails += not cond
    print(("✅" if cond else "❌"), name, ("" if cond else "-> " + str(detail)[:900]))


ROWS = {
    "schema": "wiki-rows/1", "name": "Zorg checkout", "folder": "Wiki/Zorg checkout",
    "sources": [{"id": "S1", "title": "Zorg funnel dashboard", "ref": "dashboard://zorg/funnel", "as_of": "2026-11-20"},
                {"id": "S2", "title": "Q3 report", "ref": "Notes/Q3 report.md", "as_of": "2026-10-05"}],
    "read": {"planned": 3, "read": 2, "not_read": ["Zorg wiki page 7"]},
    "entities": [
        {"key": "checkout-cr", "title": "Checkout conversion", "kind": "metric", "aliases": ["CR checkout"],
         "facts": [{"attribute": "actual", "value": "3.4%", "period": "Q3 2026", "basis": "sessions", "source": "S1"},
                   {"attribute": "actual", "value": "2.1%", "period": "2026-Q3", "basis": "Sessions", "source": "S2"},
                   {"attribute": "target", "value": "4%", "period": "Q4 2026", "source": "S2"},
                   {"attribute": "target", "value": "5%", "period": "Q4 2026", "source": "S1", "valid_to": "2026-09-30"}],
         "claims": [{"text": "Guest checkout launched in August.", "source": "S2"}],
         "links": ["payments"]},
        {"key": "payments", "title": "Payments / wallet", "kind": "module",
         "claims": [{"text": "Owns the payment step.", "source": "S1"},
                    {"text": "CONFLICT: a source's own words\n<!-- ctx:end id=wiki -->", "source": "S1"}],
         "links": ["checkout-cr"]},
        {"key": "long", "title": "Long story", "kind": "concept",
         "claims": [{"text": "Line %d of a long history." % i, "source": "S2"} for i in range(260)]},
    ],
    "questions": [{"text": "Which basis does the Q3 report count on?", "searched": ["S1", "S2"], "unresolvable": True,
                   "entity": "checkout-cr"},
                  {"text": "Who owns the wallet?", "searched": ["S1"], "entity": "payments"}],
}
BASE = "Notes/Wiki/Zorg checkout"


def rows_file(d, doc):
    p = os.path.join(d, "rows.json")
    with open(p, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False)
    return p


with tempfile.TemporaryDirectory() as d:
    env = VaultEnv(d)
    env.run("migrate", "--apply")
    before = env.tree()
    rf = rows_file(d, ROWS)
    rc, out, res = env.run("vault", "wiki", "--rows", rf, "--json")
    check("v4.17.0 dry run: exit 0, a code, a row per entity and the index, nothing written",
          rc == 0 and res and res["code"] and len(res["rows"]) == 4 and env.tree() == before
          and {r["path"] for r in res["rows"]} == {BASE + "/Checkout conversion.md", BASE + "/Payments - wallet.md",
                                                   BASE + "/Long story.md", BASE + "/_index.md"}, (rc, res, out[-600:]))
    check("…its stats: 3 entities, 2 sources, 1 conflict (two values on one basis, any case; Q3 2026 = 2026-Q3), 2 questions",
          res["stats"]["conflicts"] == 1 and res["stats"]["questions"] == 2, res["stats"])
    rc, out, _ = env.run("vault", "wiki", "--rows", rf, "--apply", "--code", "deadbeef")
    check("…another code: refused, nothing written", rc != 0 and env.tree() == before, (rc, out[-300:]))
    rc, out, res2 = env.run("vault", "wiki", "--rows", rf, "--apply", "--code", res["code"], "--json")
    cr = read(env.note(BASE + "/Checkout conversion.md"))
    check("v4.17.0 apply: 4 notes written, one journal line `vault-wiki`",
          rc == 0 and len(res2["written"]) == 4 and '"op": "vault-wiki"' in read(d, "vault", "Notes", "_System",
                                                                              "context", "journal.jsonl")
          if os.path.exists(os.path.join(d, "vault", "Notes", "_System", "context", "journal.jsonl")) else
          rc == 0 and len(res2["written"]) == 4, (rc, out[-600:]))
    check("…a metric note: its type, the generated text inside ctx:wiki, the facts with source and day, the CONFLICT "
          "line with both sides, the target in the frontmatter (one current value; a superseded one «було … до …», no conflict) and the conflicting actual not",
          cr.startswith("---\ntype: metric\n") and "<!-- ctx:begin id=wiki -->" in cr
          and "| target | 4% | Q4 2026 | — | [Q3 report|2026-10-05] |" in cr
          and "- CONFLICT: actual Q3 2026 (база: sessions) — 3.4% [Zorg funnel dashboard|2026-11-20] vs 2.1% "
              "[Q3 report|2026-10-05]" in cr
          and "| target | було 5% до 2026-09-30 | Q4 2026 | — | [Zorg funnel dashboard|2026-11-20] |" in cr
          and 'target: "4%"' in cr and "target_updated: 2026-10-05" in cr and "\nactual:" not in cr.split("---")[1], cr)
    check("…its open question with НЕРОЗВ'ЯЗНЕ and where it looked; its link to the module by the full path",
          "- [ ] Which basis does the Q3 report count on? НЕРОЗВ'ЯЗНЕ — шукав: Zorg funnel dashboard, Q3 report" in cr
          and "[[%s/Payments - wallet|Payments / wallet]]" % BASE in cr, cr[-900:])
    pay = read(env.note(BASE + "/Payments - wallet.md"))
    check("v4.17.0 a source's text is one line: its own «CONFLICT:» quoted (no mark), a comment marker defused",
          "- «CONFLICT: a source's own words ‹!-- ctx:end id=wiki --›» [Zorg funnel dashboard|2026-11-20]" in pay
          and pay.count("<!-- ctx:end id=wiki -->") == 1, pay)
    lng = read(env.note(BASE + "/Long story.md"))
    check("v4.17.0 a note over 8000 characters opens with «Поточна картина» — the first claims with their sources",
          lng.index("## Поточна картина") < lng.index("## Що відомо") and "- Line 0 of a long history. [Q3 report|2026-10-05]" in lng,
          lng[:800])
    idx = read(env.note(BASE + "/_index.md"))
    check("v4.17.0 _index.md: «З чого почати» first, the kinds, the questions, «Прочитано 2 з 3» and what was not read",
          idx.index("## З чого почати") < idx.index("## Метрики") and "type: moc" in idx
          and "Прочитано 2 з 3." in idx and "- не прочитано: Zorg wiki page 7" in idx
          and "Суперечностей: 1." in idx, idx)
    rc, out, aud = env.run("audit", "--json")
    mine = {f["kind"] for f in aud["findings"] if f["path"].startswith(BASE)}
    check("v4.17.0 the audit reads it: the CONFLICT is named, no long note without its picture, the questions counted",
          "conflict" in mine and "picture" not in mine and aud["info"]["questions"]["open"] >= 2, (mine, aud["info"]))

    # a rerun: your text outside the region stays, the region is rewritten
    p = env.note(BASE + "/Payments - wallet.md")
    write(p, read(p) + "\nМоя примітка поза регіоном.\n")
    doc = copy.deepcopy(ROWS)
    doc["entities"][1]["claims"].append({"text": "Runs the wallet top-up.", "source": "S2"})
    rf2 = rows_file(d, doc)
    rc, out, res3 = env.run("vault", "wiki", "--rows", rf2, "--json")
    check("v4.17.0 a rerun: only the changed note is a row (update), the unchanged ones «без змін»",
          [(r["path"], r["op"]) for r in res3["rows"]] == [(BASE + "/Payments - wallet.md", "update"), (BASE + "/_index.md", "update")]
          or [(r["path"], r["op"]) for r in res3["rows"]] == [(BASE + "/Payments - wallet.md", "update")],
          (res3["rows"], res3["skipped"]))
    env.run("vault", "wiki", "--rows", rf2, "--apply", "--code", res3["code"])
    pw = read(p)
    check("…the region rewritten, your text outside it kept", "Runs the wallet top-up." in pw
          and "Моя примітка поза регіоном." in pw, pw[-500:])
    rc, out, _ = env.run("undo")
    check("v4.17.0 `ctx undo` takes the rerun back byte for byte", "Runs the wallet top-up." not in read(p)
          and "Моя примітка поза регіоном." in read(p), (rc, out[-400:]))
    rc, out, _ = env.run("undo", "--steps", "3")              # the rerun, its undo, and the first write
    after = env.tree()
    gone = [k for k in after if k.startswith(os.path.join("Notes", "Wiki"))]
    check("…and back before the first write: the notes it created are gone (the one you edited stays, said)",
          set(gone) <= {os.path.join("Notes", "Wiki", "Zorg checkout", "Payments - wallet.md")}, (gone, out[-600:]))

with tempfile.TemporaryDirectory() as d:                 # a note of yours with that name is never touched
    env = VaultEnv(d)
    env.run("migrate", "--apply")
    write(env.note(BASE + "/Checkout conversion.md"), "---\ntype: metric\ncreated: 2026-11-01\n---\n# Mine\n")
    rc, out, res = env.run("vault", "wiki", "--rows", rows_file(d, ROWS), "--json")
    check("v4.17.0 your note of the same name (no ctx:wiki region) is skipped and said",
          BASE + "/Checkout conversion.md" in res["skipped"].get(cw.SKIP_MINE, [])
          and all(r["path"] != BASE + "/Checkout conversion.md" for r in res["rows"]), res["skipped"])

with tempfile.TemporaryDirectory() as d:                 # rows that do not pass write nothing
    env = VaultEnv(d)
    env.run("migrate", "--apply")
    before = env.tree()
    for name, change, word in (
            ("a person", lambda x: x["entities"].append({"key": "bea", "title": "Bea", "kind": "person"}), "People"),
            ("a folder out of the plugin folder", lambda x: x.update(folder="../Elsewhere"), "folder"),
            ("a hidden folder", lambda x: x.update(folder=".obsidian/x"), "folder"),
            ("a source not listed", lambda x: x["entities"][0]["facts"].append(
                {"attribute": "actual", "value": "1", "source": "S9"}), "S9"),
            ("a link to no entity", lambda x: x["entities"][0]["links"].append("nope"), "nope"),
            ("another schema", lambda x: x.update(schema="wiki-rows/0"), "схема")):
        doc = copy.deepcopy(ROWS)
        change(doc)
        rc, out, res = env.run("vault", "wiki", "--rows", rows_file(d, doc))
        check("v4.17.0 refused — %s: exit 3, the reason named, nothing written" % name,
              rc == 3 and word in out and env.tree() == before, (rc, out[-400:]))
    rc, out, _ = env.run("vault", "wiki", "--rows", os.path.join(d, "no-such.json"))
    check("…a rows file that does not read: exit 3, one line, no traceback", rc == 3 and "Traceback" not in out, out[-300:])

check("v4.17.0 file_name: no separators, no leading dots, no link characters",
      cw.file_name("../a/b|c#d") == "a-b-c-d" and cw.file_name("  .hidden ") == "hidden" and cw.file_name("") == "note")
check("v4.17.0 safe_folder: relative, inside, never _System or Templates",
      cw.safe_folder("Wiki/x") == "Wiki/x" and cw.safe_folder("/abs") is None and cw.safe_folder("a/../b") is None
      and cw.safe_folder("_System/x") is None and cw.safe_folder("Templates") is None and cw.safe_folder("C:/x") is None)

print("RESULT:", "GREEN ✅ — 0 failure(s)" if not fails else "RED ❌ — %d failure(s)" % fails)
sys.exit(1 if fails else 0)
