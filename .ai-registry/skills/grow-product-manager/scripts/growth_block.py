#!/usr/bin/env python3
"""Grow PM — the reader of the growth block (since v4.22.0): the user's own development, written into their
`local-context.md` by an outside self-development tool under the contract growth/v1
(references/growth-block-protocol.md).

The block is a region of the `generated` namespace with id `growth`:

    <!-- generated:begin id=growth v=1 -->
    ## <heading>
    - **Контракт:** growth/v1
    - **Станом на:** YYYY-MM-DD
    …
    #### Фокус-навички
    - <skill>: рівень A → B · <state>: … · висновок: <verdict> (<who set it>)
    #### Квести в роботі
    #### Для 1-1
    #### Кандидати в цілі
    <!-- generated:end id=growth -->

Grow PM only reads it: no skill writes inside it (references/vault-schema.md → Generated regions); its writer
rewrites it whole.

- read(text, today=None)   the block as a dict: found, ok, why, contract, version, as_of, age_days, stale, fields,
                           focus, quests, one_on_one, goal_candidates, extra_sections. ok is False when the block is
                           broken (its markers do not pair), carries another version or contract, or has no date;
                           then nothing of it is to be used.
- CLI                      python3 growth_block.py <path to local-context.md> [--today YYYY-MM-DD] → JSON on stdout;
                           a missing file is {"found": false}. Exit 0 always: a missing or broken block is not an
                           error of the run, the skill says so in one line and goes on.

Reads only the file it is given. Stdlib only.
"""
import datetime as dt
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ctx_regions  # noqa: E402

CONTRACT = "growth/v1"
STALE_DAYS = 30
SECTIONS = {
    "фокус-навички": "focus",
    "квести в роботі": "quests",
    "для 1-1": "one_on_one",
    "кандидати в цілі": "goal_candidates",
}
_FIELD = re.compile(r"^-\s+\*\*(.+?):\*\*\s*(.*)$")
_SECTION = re.compile(r"^####\s+(.+?)\s*$")
_VERSION = re.compile(r"<!--\s*generated:begin\s+id=growth\b[^>]*?\bv=(\d+)")
_FOCUS = re.compile(r"^(?P<skill>.+?):\s*рівень\s+(?P<now>\d+)\s*→\s*(?P<target>\d+)\s*·\s*(?P<state>[^:·]+?):"
                    r"(?P<counts>[^·]*)·\s*висновок:\s*(?P<verdict>.+?)\s*\((?P<by>[^()]*)\)\s*$")
_EMPTY = ("немає", "нових пунктів немає")


def _focus(line):
    m = _FOCUS.match(line)
    if not m:
        return {"line": line}
    by = m.group("by").strip()
    return {"line": line, "skill": m.group("skill").strip(), "level_now": int(m.group("now")),
            "level_target": int(m.group("target")), "state": m.group("state").strip(),
            "counts": m.group("counts").strip(), "verdict": m.group("verdict").strip(),
            "verdict_by": by, "verdict_is_draft": "чернетка" in by.lower()}


def _date(value):
    try:
        return dt.date.fromisoformat((value or "").strip()[:10])
    except ValueError:
        return None


def read(text, today=None):
    """The growth block of a local-context.md text — see the module's doc."""
    regions, problems = ctx_regions.parse(text or "")
    mine = [r for r in regions if r["ns"] == "generated" and r["id"] == "growth"]
    broken = [p for p in problems if p["ns"] == "generated" and p["id"] == "growth"]
    if not mine and not broken:
        return {"found": False}
    if broken or len(mine) != 1:
        return {"found": True, "ok": False, "why": "broken",
                "message": "The growth block's markers do not pair; nothing of it is used."}
    region = mine[0]
    head = text[region["start"]:region["inner_start"]]
    v = _VERSION.search(head)
    version = int(v.group(1)) if v else None
    fields, lists, extra, current = {}, {k: [] for k in SECTIONS.values()}, {}, None
    for raw in region["inner"].splitlines():
        line = raw.strip()
        if not line or line.startswith("## "):
            continue
        s = _SECTION.match(line)
        if s:
            name = s.group(1).strip()
            current = SECTIONS.get(name.lower(), name)
            if current not in lists:
                extra.setdefault(current, [])
            continue
        if current is None:
            f = _FIELD.match(line)
            if f:
                fields[f.group(1).strip()] = f.group(2).strip()
            continue
        if line.startswith("- "):
            item = line[2:].strip()
            target = lists.get(current, extra.get(current))
            if target is not None and item.lower().rstrip(".") not in _EMPTY and not item.lower().startswith("немає:"):
                target.append(item)
    contract = fields.get("Контракт")
    as_of = _date(fields.get("Станом на"))
    out = {"found": True, "ok": True, "contract": contract, "version": version,
           "as_of": as_of.isoformat() if as_of else None, "fields": fields,
           "focus": [_focus(x) for x in lists["focus"]], "quests": lists["quests"],
           "one_on_one": lists["one_on_one"], "goal_candidates": lists["goal_candidates"], "extra_sections": extra}
    if version != 1 or contract != CONTRACT:
        out.update(ok=False, why="version",
                   message=f"The block carries {contract or 'no contract'} (v={version}); this reader knows {CONTRACT} only.")
    elif not as_of:
        out.update(ok=False, why="no-date", message="The block has no «Станом на» date; nothing of it is used.")
    if as_of and today:
        out["age_days"] = (today - as_of).days
        out["stale"] = out["age_days"] > STALE_DAYS
    return out


def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    path = os.path.expanduser(argv[0])
    today = dt.date.today()
    if "--today" in argv:
        today = _date(argv[argv.index("--today") + 1]) or today
    if not os.path.isfile(path):
        print(json.dumps({"found": False, "path": path}, ensure_ascii=False))
        return 0
    with open(path, encoding="utf-8", errors="replace") as fh:
        result = read(fh.read(), today)
    result["path"] = path
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
