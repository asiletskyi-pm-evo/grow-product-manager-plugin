#!/usr/bin/env python3
"""TC-growth-4220 — scripts/growth_block.py, the reader of the growth block (since v4.22.0).

The user's own development, written into local-context.md by an outside tool under growth/v1
(references/growth-block-protocol.md). The reader takes the fields and the four sections; marks a verdict that is a
draft of the tool, not the user's own; refuses a broken block, another version and a block with no date; says when it
is stale. Fictional fixture: testing/fixtures/growth-block/context.md. Stdlib only; run from the repo root:

  python3 testing/growth_block_test.py
"""
import datetime as dt
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
try:
    import growth_block as gb  # noqa: E402
except ImportError:
    gb = None
fails = 0
FIX = os.path.join(ROOT, "testing", "fixtures", "growth-block", "context.md")


def check(name, cond, detail=""):
    global fails
    fails += not cond
    print(("✅" if cond else "❌"), name, ("" if cond else "-> " + str(detail)[:700]))


if gb is None:
    check("v4.22.0 scripts/growth_block.py exists", False, "no module growth_block")
    print("RESULT: RED ❌")
    sys.exit(1)

TEXT = open(FIX, encoding="utf-8").read()
TODAY = dt.date(2026, 12, 3)
r = gb.read(TEXT, TODAY)

check("the block is found and usable", r.get("found") and r.get("ok"), r)
check("contract and version", (r.get("contract"), r.get("version")) == ("growth/v1", 1), r)
check("date and age", (r.get("as_of"), r.get("age_days"), r.get("stale")) == ("2026-11-27", 6, False), r)
check("fields before the sections", r["fields"].get("Щабель") == "Middle PM → Senior PM", r["fields"])
check("two focus skills", len(r["focus"]) == 2, r["focus"])
exp, res = r["focus"]
check("a focus line is parsed", (exp["skill"], exp["level_now"], exp["level_target"], exp["verdict"]) ==
      ("Експерименти (A/B test)", 3, 4, "Готовий до переходу"), exp)
check("the user's own verdict is not a draft", exp["verdict_is_draft"] is False, exp)
check("the tool's verdict is a draft", res["verdict_is_draft"] is True, res)
check("one quest", len(r["quests"]) == 1, r["quests"])
check("two points for the 1-1", len(r["one_on_one"]) == 2, r["one_on_one"])
check("one goal candidate", len(r["goal_candidates"]) == 1 and "критеріями" in r["goal_candidates"][0], r["goal_candidates"])
check("the user's own text outside the block is not read", "Власний текст" not in json.dumps(r, ensure_ascii=False), r)

empty = TEXT.replace(TEXT[TEXT.index("#### Квести"):TEXT.index("<!-- generated:end")],
                     "#### Квести в роботі\n- немає\n\n#### Для 1-1\n- Нових пунктів немає\n\n"
                     "#### Кандидати в цілі\n- немає: ціль варто ставити з «Практики» на реальній задачі\n\n")
e = gb.read(empty, TODAY)
check("«немає» lines are empty lists", (e["quests"], e["one_on_one"], e["goal_candidates"]) == ([], [], []), e)

check("no block", gb.read("# Local Context\n\nnothing\n", TODAY) == {"found": False})
broken = TEXT.replace("<!-- generated:end id=growth -->", "")
b = gb.read(broken, TODAY)
check("a broken block is refused", (b.get("found"), b.get("ok"), b.get("why")) == (True, False, "broken"), b)
v2 = TEXT.replace("id=growth v=1", "id=growth v=2").replace("growth/v1", "growth/v2")
x = gb.read(v2, TODAY)
check("another version is refused", (x.get("ok"), x.get("why")) == (False, "version"), x)
nodate = TEXT.replace("- **Станом на:** 2026-11-27\n", "")
n = gb.read(nodate, TODAY)
check("a block with no date is refused", (n.get("ok"), n.get("why")) == (False, "no-date"), n)
old = gb.read(TEXT, dt.date(2027, 1, 15))
check("an old block is stale", old.get("stale") is True and old.get("age_days") == 49, old)

out = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "growth_block.py"), FIX, "--today", "2026-12-03"],
                     capture_output=True, text=True)
cli = json.loads(out.stdout)
check("CLI reads the file", out.returncode == 0 and cli.get("ok") and cli.get("age_days") == 6, out.stdout[:300])
out = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "growth_block.py"), FIX + ".missing"],
                     capture_output=True, text=True)
check("CLI on a missing file", out.returncode == 0 and json.loads(out.stdout)["found"] is False, out.stdout)

print("RESULT:", "GREEN ✅" if not fails else f"RED ❌ ({fails})")
sys.exit(1 if fails else 0)
