#!/usr/bin/env python3
"""TC-ctx-4000-audit — `ctx audit` (scripts/ctx_audit.py) and its line in `ctx health` (since v4.0.0).

The fictional Zorg vault of testing/fixtures/audit/ — one of each fault in the plugin folder Notes/: an orphan, a link to
nothing, a link to a path that is not there (one note of its name elsewhere — fixable), a name the core shares (an
ambiguous link), a region with no end, two regions of one namespace without an id with an unknown namespace and a heading
both inside and outside, notes missing `type` or `created` (fixable when the folder or a date says), a type outside the
taxonomy, a `.bak` and a `_backup_*` folder, an evicted note — and nothing else wrong: `_System/` and `Templates/` are
the plugin's own. The audit reads only: the vault and the store are the same after it; it keeps its last result in
~/.grow-pm/audit/last.json and counts what is new since; `--all` adds the cores as counts. Stdlib only; run from the
repo root:

  env -u GROW_PM_CONTEXT_PATH -u GROW_PM_PROVIDER_PATHS python3 testing/ctx_audit_test.py
"""
import json, os, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "testing"))
from ctx_vaultenv import VaultEnv, read, write  # noqa: E402
sys.path.insert(0, os.path.join(ROOT, "scripts"))
try:
    import ctx_audit as ca  # noqa: E402
except ImportError:
    ca = None
fails = 0


def check(name, cond, detail=""):
    global fails
    fails += not cond
    print(("✅" if cond else "❌"), name, ("" if cond else "-> " + str(detail)[:900]))


if ca is None:
    check("v4.0.0 scripts/ctx_audit.py exists", False, "no module ctx_audit")
    print("RESULT: RED ❌")
    sys.exit(1)

STANDUP = "Notes/Meetings/Standup 2026-10-01.md"


def by_kind(res, kind):
    return [f for f in res["findings"] if f["kind"] == kind]


with tempfile.TemporaryDirectory() as d:
    env = VaultEnv(d)
    before = env.tree()
    rc, out, res = env.run("audit", "--json")
    check("v4.0.0 `ctx audit` runs (exit 0) over your layer", rc == 0 and res and res["scope"] == "own", (rc, out[-800:]))
    f = {k: by_kind(res, k) for k in ("orphan", "dead", "ambiguous", "region", "schema", "backup")}
    check("v4.0.0 orphan: the notes with no link either way — a Jira key's mention is no link — not _System/, not "
          "Templates/, not the evicted one",
          [x["path"] for x in f["orphan"]] == ["Notes/Mention only.md", "Notes/Orphan.md"]
          and all(x["fixable"] for x in f["orphan"]), f["orphan"])
    dead = {x["detail"]["target"]: x for x in f["dead"]}
    check("v4.0.0 dead: a link to nothing — not fixable; a path that is not there with one note of its name — fixable",
          set(dead) == {"Nowhere at all", "Notes/Old/Roadmap"} and dead["Nowhere at all"]["fixable"] is False
          and dead["Notes/Old/Roadmap"]["fixable"] is True
          and dead["Notes/Old/Roadmap"]["detail"]["candidates"] == ["Notes/Roadmap.md"]
          and all(x["path"] == STANDUP for x in f["dead"]), f["dead"])
    check("v4.0.0 ambiguous: `[[bea]]` names your card and the core's, `[[plan]]` too — fixable (a full path)",
          [(x["path"], x["detail"]["target"]) for x in f["ambiguous"]] == [(STANDUP, "bea"), ("Notes/Region link.md", "bea"),
                                                                           ("Notes/Region link.md", "plan")]
          and f["ambiguous"][0]["fixable"] and len(f["ambiguous"][0]["detail"]["candidates"]) == 2, f["ambiguous"])
    regs = sorted((x["path"], x["detail"]["why"]) for x in f["region"])
    check("v4.0.0 region: a begin with no end; two without an id, an unknown namespace, a heading inside and outside — "
          "none fixable", regs == [("Notes/Broken region.md", "unclosed"), ("Notes/Two related.md", "heading-twice"),
                                   ("Notes/Two related.md", "no-id"), ("Notes/Two related.md", "unknown-ns")]
          and not any(x["fixable"] for x in f["region"]), regs)
    sch = {x["path"]: x for x in f["schema"]}
    check("v4.0.0 schema: a meeting with no frontmatter — type by its folder and created by its name, fixable",
          sch.get("Notes/Meetings/Sync 2026-10-09.md", {}).get("detail") == {
              "missing": ["type", "created"], "derived": {"type": "meeting-notes", "created": "2026-10-09"}}
          and sch["Notes/Meetings/Sync 2026-10-09.md"]["fixable"], sch.get("Notes/Meetings/Sync 2026-10-09.md"))
    check("…`created` from the note's `date`, from a date in its name — fixable",
          sch.get("Notes/Meetings/Pricing review.md", {}).get("detail", {}).get("derived") == {"created": "2026-09-30"}
          and sch.get("Notes/Meetings/Retro 2026-10-05.md", {}).get("detail", {}).get("derived") == {"created": "2026-10-05"},
          [sch.get("Notes/Meetings/Pricing review.md"), sch.get("Notes/Meetings/Retro 2026-10-05.md")])
    check("…a note at the top with no frontmatter: nothing to derive — not fixable",
          sch.get("Notes/Orphan.md", {}).get("fixable") is False
          and sch["Notes/Orphan.md"]["detail"]["missing"] == ["type", "created"], sch.get("Notes/Orphan.md"))
    check("…a folder of several types (Research/): the type is not derived — not fixable",
          sch.get("Notes/Research/Market notes.md", {}).get("fixable") is False
          and sch["Notes/Research/Market notes.md"]["detail"] == {"missing": ["type"], "derived": {}},
          sch.get("Notes/Research/Market notes.md"))
    check("…_System/, Templates/ and the evicted note are not checked",
          not any(p.startswith(("Notes/_System/", "Notes/Templates/")) or p == "Notes/Evicted note.md" for p in sch),
          sorted(sch))
    check("…a type outside the taxonomy is information: meeting 1, research 4",
          res["info"]["types"].get("meeting") == 1 and res["info"]["types"].get("research") == 4
          and "meeting-notes" not in res["info"]["types"], res["info"])
    bk = sorted(x["path"] for x in f["backup"])
    check("v4.0.0 backup: a `_backup_*` folder of the vault and a `.bak` in your layer — named, not fixable",
          bk == ["Notes/Roadmap.md.bak", "_backup_before_cleanup"] and not any(x["fixable"] for x in f["backup"]), bk)
    check("v4.0.0 information: names shared with the core (bea.md, plan.md), notes no link reaches, the evicted note unchecked",
          res["info"]["shared_names"] == ["bea.md", "plan.md"] and res["info"]["no_inbound"] >= 1 and res["counts"]["unchecked"] == 1,
          res["info"])
    check("v4.0.0 counts: every kind, the fixable ones together",
          res["counts"]["orphan"] == 2 and res["counts"]["dead"] == 2 and res["counts"]["ambiguous"] == 3
          and res["counts"]["region"] == 4 and res["counts"]["fixable"] == sum(1 for x in res["findings"] if x["fixable"]),
          res["counts"])
    check("v4.0.0 the audit reads only: the vault is the same after it", env.tree() == before)
    cache = os.path.join(env.home, ".grow-pm", "audit", "last.json")
    data = json.loads(read(cache)) if os.path.isfile(cache) else {}
    check("v4.0.0 the last result is kept in ~/.grow-pm/audit/last.json (context-audit/1): when, the counts, the signatures",
          data.get("schema") == "context-audit/1" and data.get("counts") == res["counts"]
          and len(data.get("sigs") or []) == len(res["findings"]) and res["new"] is None, data)
    rc, out, res2 = env.run("audit", "--json")
    check("…a second audit with nothing changed: 0 new since the last", rc == 0 and res2["new"] == 0, res2 and res2["new"])
    write(env.note("Notes/Meetings/Standup 2026-10-08.md"),
          read(env.note("Notes/Meetings/Standup 2026-10-08.md")) + "\nAlso [[Gone note]].\n")
    rc, out, res3 = env.run("audit")
    check("…one new dead link: «нових від минулого аудиту: 1», and the lines name each kind with the fix",
          rc == 0 and res3["new"] == 1 and "нових від минулого аудиту: 1" in out and "мертві лінки" in out
          and "ctx vault normalize" in out and "не перевірено (iCloud): 1" in out, out[-1500:])
    rc, out, res4 = env.run("audit", "--all", "--json")
    check("v4.0.0 --all: the cores as counts — notes, orphans, dead and ambiguous links — never as findings",
          rc == 0 and res4["scope"] == "all" and res4["cores"].get("zorg-core", {}).get("notes", 0) >= 3
          and not any(x["path"].startswith("ZorgCore/") for x in res4["findings"]), res4.get("cores"))

with tempfile.TemporaryDirectory() as d:                 # a note indexed, then evicted: never opened again
    env = VaultEnv(d, evicted=())
    env.run("audit")
    env.evicted = ("Notes/Roadmap.md", "Two related.md")
    opened, real_open = [], open

    def spy(path, *a, **k):
        opened.append(str(path))
        return real_open(path, *a, **k)

    ca.open = spy
    try:
        rc, out, res = env.run("audit", "--json")
    finally:
        del ca.open
    check("v4.0.0 a note iCloud evicted after it was indexed is never opened by the audit (its regions unchecked)",
          rc == 0 and not any(p.endswith(("Roadmap.md", "Two related.md")) for p in opened)
          and not any(f["path"] == "Notes/Two related.md" for f in res["findings"] if f["kind"] == "region")
          and any(p.endswith("Broken region.md") for p in opened), [p for p in opened if p.endswith(".md")][:8])

with tempfile.TemporaryDirectory() as d:                 # acceptance: a note that is not UTF-8
    env = VaultEnv(d)
    open(env.note("Notes/Meetings/Latin1 2026-10-23.md"), "wb").write(b"---\ntype: meeting-notes\n---\n# Caf\xe9\n\n[[bea]]\n")
    rc, out, res = env.run("audit", "--json")
    mine = [f for f in res["findings"] if f["path"] == "Notes/Meetings/Latin1 2026-10-23.md"]
    check("acceptance: a note that is not UTF-8 — named in the information, none of its findings fixable",
          rc == 0 and res["info"]["not_utf8"] == ["Notes/Meetings/Latin1 2026-10-23.md"]
          and mine and not any(f["fixable"] for f in mine if f["kind"] != "orphan"), mine)

with tempfile.TemporaryDirectory() as d:                 # final review B1: a sensitive note's links never said
    env = VaultEnv(d)
    write(env.note("Notes/Meetings/1-1 Bea 2026-10-20.md"), "---\ntype: meeting-notes\ncreated: 2026-10-20\n"
                                                            "concern_owner: \"[[Severance terms]]\"\n---\n# 1-1 Bea\n\n"
                                                            "See [[Layoff plan Q4]] and [[bea]].\n")
    rc, out, res = env.run("audit", "--json")
    mine = [f for f in res["findings"] if f["path"] == "Notes/Meetings/1-1 Bea 2026-10-20.md"]
    text = env.run("audit")[1]
    check("v4.0.0 final review B1: a 1-1 note's dead and ambiguous links are counted, never named — no target, no "
          "field, no candidates, not fixable; the lines say «· sensitive»",
          mine and all(f["detail"].get("sensitive") and not f["detail"]["target"] and not f["detail"]["field"]
                       and not f["fixable"] for f in mine if f["kind"] in ("dead", "ambiguous"))
          and "Severance" not in out + text and "Layoff" not in out + text and "concern_owner" not in out + text
          and "Notes/Meetings/1-1 Bea 2026-10-20.md · sensitive" in text, (mine, text[-600:]))

with tempfile.TemporaryDirectory() as d:                 # v4.16.0: conflict marks, the picture, open questions
    env = VaultEnv(d)
    long_body = "\n".join("Рядок %d про конверсію каталогу, джерела й дати." % i for i in range(260))
    write(env.note("Notes/Conversion.md"), "---\ntype: metric\ncreated: 2026-11-01\n---\n# Conversion\n\n"
                   "Дивись [[Roadmap]].\n\n- CONFLICT: Tableau каже 3,4%, звіт Q3 — 2,1% [tableau|2026-11-20]\n"
                   "> **СУПЕРЕЧНІСТЬ:** база сесій чи відвідувачів\n\nУ тексті CONFLICT: не на початку рядка.\n\n"
                   "```\nCONFLICT: у коді не рахується\n```\n\n## Відкриті питання\n\n- [ ] Хто рахує базу?\n"
                   "- [ ] Чому впало в жовтні? НЕРОЗВ'ЯЗНЕ — джерела мовчать\n- [x] Чи є Q2? Так\n\n## Далі\n\n"
                   "- [ ] не питання, бо поза розділом\n")
    write(env.note("Notes/Meetings/1-1 Bea 2026-10-21.md"), "---\ntype: meeting-notes\ncreated: 2026-10-21\n---\n"
                   "# 1-1 Bea\n\nДив. [[Roadmap]].\n\nCONFLICT: Severance terms differ\n")
    write(env.note("Notes/Long story.md"), "---\ntype: research\ncreated: 2026-11-02\n---\n# Long\n\n[[Roadmap]]\n\n"
                   "## Контекст\n\n" + long_body + "\n")
    write(env.note("Notes/Long with picture.md"), "---\ntype: research\ncreated: 2026-11-02\n---\n# Long\n\n"
                   "[[Roadmap]]\n\n## Поточна картина\n\nКоротко.\n\n## Контекст\n\n" + long_body + "\n")
    before = env.tree()
    rc, out, res = env.run("audit", "--json")
    con = {x["path"]: x for x in by_kind(res, "conflict")}
    check("v4.16.0 conflict: a note's open marks — a bullet, a quote, bold, any language; never mid-line, never in code "
          "— counted, the first one's text kept; not fixable",
          rc == 0 and con.get("Notes/Conversion.md", {}).get("detail") == {
              "count": 2, "first": "Tableau каже 3,4%, звіт Q3 — 2,1% [tableau|2026-11-20]"}
          and not con["Notes/Conversion.md"]["fixable"], (rc, con, out[-600:]))
    check("…a sensitive note's mark is counted, its words never said",
          con.get("Notes/Meetings/1-1 Bea 2026-10-21.md", {}).get("detail") == {"count": 1, "first": ""}
          and "Severance" not in out + env.run("audit")[1], con)
    pic = [x["path"] for x in by_kind(res, "picture")]
    check("v4.16.0 picture: a long note whose first `##` is not «Поточна картина» — named; one that opens with it, or a "
          "short one, never; not fixable",
          pic == ["Notes/Long story.md"] and all(not x["fixable"] for x in by_kind(res, "picture"))
          and by_kind(res, "picture")[0]["detail"]["chars"] > 8000, by_kind(res, "picture"))
    check("v4.16.0 open questions are information, never a finding: the unticked tasks under «Відкриті питання», and of "
          "them НЕРОЗВ'ЯЗНЕ — a ticked one and one under another heading never count",
          res["info"]["questions"] == {"notes": 1, "open": 2, "unresolvable": 1}, res["info"].get("questions"))
    text = env.run("audit")[1]
    check("…the lines: «незакриті суперечності», «довгі нотатки без «Поточна картина»», «відкриті питання: 2 у 1 "
          "нотатках, з них нерозв'язних 1»",
          "незакриті суперечності: 2" in text and "Notes/Conversion.md: 2 — «Tableau каже" in text
          and "довгі нотатки без «Поточна картина»: 1" in text
          and "відкриті питання: 2 у 1 нотатках, з них нерозв'язних 1" in text, text[-1200:])
    check("…the audit still reads only: the vault is the same after it",
          {k: v for k, v in env.tree().items() if "/.grow-pm/" not in k} == {k: v for k, v in before.items()
                                                                          if "/.grow-pm/" not in k})
    env.run("migrate", "--apply")                        # `ctx health` reads a store
    env.run("audit")
    rc, out, hres = env.run("health", "--json")
    lines = [l for l in (hres or {}).get("lines", []) if "суперечності" in l["text"]]
    check("v4.16.0 health: «аудит вейлта: незакриті суперечності в 2 нотатках» ⚠ → ctx audit (the brief's prefix)",
          len(lines) == 1 and lines[0]["level"] == "warn" and lines[0]["text"].startswith("аудит вейлта: незакриті")
          and lines[0]["fix"] == "ctx audit", lines)

with tempfile.TemporaryDirectory() as d:                 # the line in `ctx health`
    env = VaultEnv(d)
    rc, out, _ = env.run("migrate", "--apply")
    rc, out, res = env.run("health", "--json")
    lines = [l for l in (res or {}).get("lines", []) if "аудит" in l["text"]]
    check("v4.0.0 health before any audit: «аудит вейлта ще не запускався» ⚠ with the command",
          rc == 0 and len(lines) == 1 and lines[0]["level"] == "warn" and "ще не запускався" in lines[0]["text"]
          and lines[0]["fix"] == "ctx audit", (rc, lines, out[-500:]))
    env.run("audit")
    rc, out, res = env.run("health", "--json")
    lines = [l for l in (res or {}).get("lines", []) if "аудит" in l["text"]]
    check("v4.0.0 health after the audit: the fixable findings ⚠ → ctx vault normalize; broken regions ✋",
          any(l["level"] == "warn" and "виправних" in l["text"] and l["fix"] == "ctx vault normalize" for l in lines)
          and any(l["level"] == "act" and "регіони" in l["text"] for l in lines), lines)

FA = read(ROOT, "skills", "focus-advisor", "SKILL.md")
CM = read(ROOT, "commands", "context.md")
check("v4.0.0 the health lines reach the morning brief: focus-advisor names the two prefixes ctx_audit.health writes "
      "(«аудит вейлта», «регіони зламані») and the command, and /context takes `audit`",
      "begins `аудит вейлта`" in FA and "`регіони зламані`" in FA and "/grow-product-manager:context audit" in FA
      and "`audit`" in CM)
import ctx_show as csh  # noqa: E402
lines = ca.health(os.path.join(tempfile.gettempdir(), "no-such-home"), True, "2026-10-29")
check("…and ctx_audit.health's lines begin so", all(t.startswith(("аудит вейлта", "регіони зламані")) for _, t, _ in lines)
      and lines, lines)

print("RESULT:", "GREEN ✅ — 0 failure(s)" if not fails else "RED ❌ — %d failure(s)" % fails)
sys.exit(1 if fails else 0)
