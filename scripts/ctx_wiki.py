#!/usr/bin/env python3
"""Grow PM — `ctx vault wiki`: a wiki of your sources, written in one pass by one writer (since v4.17.0).

The distill mode of knowledge-library (references/distill-protocol.md) reads a corpus with extractor subagents, folds
their rows into one file of schema `wiki-rows/1` and hands it here. This module never reads a source and never decides
what a source says: it checks the rows, lays them out as notes and writes them — the only writer of the wiki, so two
workers never write one page at once.

A note per entity under `<plugin folder>/<folder>/`, its generated text inside the region `ctx:wiki` (vault-schema.md →
Registry): a rerun rewrites the region and leaves your text outside it. Every claim and fact ends `[<source>|<as of>]`;
two values of one attribute, period and basis are a `CONFLICT:` line with both, never one picked (data-integrity-
protocol.md Gate Check 3); a note over ctx_index.PICTURE_CHARS opens with «Поточна картина»; the questions nothing
answered close the note and the index. `_index.md` — «З чого почати»: the most linked entities first, then every kind,
the sources and what was not read.

- load(path)                  the rows file → (doc, [errors])
- plan(sctx, doc, today)      {rows, files, skipped, errors, code, stats} — files: {rel: sha1 of today's bytes | None}
- apply(sctx, p, snapshot, journal, now)   the write: one snapshot of the files it changes, one journal line `vault-wiki`
                              with every note (created or before/after) — `ctx undo` takes it back
- render(p, written)          the lines

A person is never an entity here (the People contour keeps people). Paths come from the rows' titles through
file_name(): no folder separators, no leading dots, nothing outside the folder. Stdlib only.
"""
import collections
import datetime
import hashlib
import json
import os
import re
import sys
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ctx_audit as ca  # noqa: E402
import ctx_bridges as cbr  # noqa: E402
import ctx_common as cc  # noqa: E402
import ctx_facts as cf  # noqa: E402
import ctx_index as ci  # noqa: E402
import ctx_normalize as cnz  # noqa: E402
import ctx_store as cs  # noqa: E402

N = cc.N
SCHEMA = "wiki-rows/1"
OP = "vault-wiki"
REGION = "wiki"
INDEX = "_index"
MAX_ENTITIES = 400
# kind → the `type` of its note (vault-schema.md Type Taxonomy; ctx_audit.TAXONOMY_EXTRA)
KINDS = {"metric": "metric", "team": "team", "module": "module", "mission": "mission", "project": "project",
         "feature": "feature", "epic": "epic", "decision": "decision", "term": "glossary", "concept": "knowledge-source",
         "process": "knowledge-source", "product": "knowledge-source", "other": "knowledge-source"}
REFUSED = {"person", "people", "employee", "candidate"}
KIND_TITLES = {"metric": "Метрики", "team": "Команди", "module": "Модулі", "mission": "Місії", "project": "Проєкти",
               "feature": "Фічі", "epic": "Епіки", "decision": "Рішення", "term": "Терміни", "concept": "Поняття",
               "process": "Процеси", "product": "Продукти", "other": "Інше"}
START = 7                                       # the entities «З чого почати» names
_KEY = re.compile(r"^[a-z0-9][a-z0-9._-]{0,79}$")
_DAY = re.compile(r"^\d{4}-\d{2}-\d{2}$")
SKIP_MINE = "нотатка з такою назвою вже твоя (без регіону ctx:wiki) — не чіпаю"
SKIP_SAME = "без змін"
SKIP_UNREAD = "не читається (iCloud або не UTF-8) — не чіпаю"


# ------------------------------------------------------------------ the rows
def load(path):
    """The rows file → (doc, errors). A file that does not read or parse is one error, never a traceback."""
    try:
        with open(path, encoding="utf-8") as f:
            doc = json.load(f)
    except (OSError, ValueError) as e:
        return None, ["файл рядків не читається: %s" % (getattr(e, "strerror", None) or e)]
    return doc, validate(doc)


def _s(v):
    return v.strip() if isinstance(v, str) else ""


def safe_folder(folder):
    """A folder inside the plugin folder: relative, no `..`, no part that starts with a dot or `_System`, or None."""
    raw = N(_s(folder)).replace("\\", "/")
    f = raw.strip("/")
    parts = [p for p in f.split("/") if p]
    if not parts or raw.startswith("/") or re.match(r"^[A-Za-z]:", f):
        return None
    if any(p in ("..", ".") or p.startswith(".") or p.casefold() in ("_system", "templates") for p in parts):
        return None
    if any(re.search(r"[:*?\"<>|\x00-\x1f]", p) for p in parts):
        return None
    return "/".join(parts)


def file_name(title):
    """A title as a file name (no `.md`): no folder separators, no characters a file system or a wiki link refuses, no
    leading dots, at most 120 characters, NFC."""
    t = unicodedata.normalize("NFC", _s(title))
    t = re.sub(r"[\\/:*?\"<>|#^\[\]\x00-\x1f]+", "-", t)
    t = re.sub(r"\s+", " ", t).strip(" .-")
    return t[:120].rstrip(" .-") or "note"


def validate(doc):
    errs = []
    if not isinstance(doc, dict) or doc.get("schema") != SCHEMA:
        return ["схема не %s" % SCHEMA]
    if not _s(doc.get("name")):
        errs.append("немає name — як зветься вікі")
    if safe_folder(doc.get("folder")) is None:
        errs.append("folder — тека всередині теки плагіна, без `..`, без крапки на початку, не _System/Templates")
    srcs = doc.get("sources")
    ids = set()
    if not isinstance(srcs, list) or not srcs:
        errs.append("немає sources")
        srcs = []
    for i, s in enumerate(srcs):
        if not isinstance(s, dict) or not _s(s.get("id")) or not _s(s.get("title")) or not _s(s.get("ref")):
            errs.append("sources[%d]: потрібні id, title, ref" % i)
            continue
        if s["id"] in ids:
            errs.append("sources: id %s двічі" % s["id"])
        ids.add(s["id"])
        if not _DAY.match(_s(s.get("as_of"))):
            errs.append("sources[%s]: as_of — день YYYY-MM-DD" % s["id"])
    ents = doc.get("entities")
    if not isinstance(ents, list) or not ents:
        errs.append("немає entities")
        ents = []
    if len(ents) > MAX_ENTITIES:
        errs.append("сутностей %d — більше за %d: розбий вікі на частини" % (len(ents), MAX_ENTITIES))
    keys = set()
    for i, e in enumerate(ents):
        where = "entities[%s]" % (e.get("key") if isinstance(e, dict) and _s(e.get("key")) else i)
        if not isinstance(e, dict):
            errs.append("%s: не об'єкт" % where)
            continue
        if not _KEY.match(_s(e.get("key"))):
            errs.append("%s: key — латиниця, цифри, . _ -" % where)
        elif e["key"] in keys:
            errs.append("%s: key двічі" % where)
        keys.add(_s(e.get("key")))
        kind = _s(e.get("kind")).lower()
        if kind in REFUSED:
            errs.append("%s: людина не стає сторінкою вікі (контур People)" % where)
        elif kind not in KINDS:
            errs.append("%s: kind — одне з %s" % (where, ", ".join(sorted(KINDS))))
        if not _s(e.get("title")):
            errs.append("%s: немає title" % where)
        for j, f in enumerate(e.get("facts") or []):
            if not isinstance(f, dict) or not _s(f.get("attribute")) or not _s(str(f.get("value", ""))):
                errs.append("%s.facts[%d]: потрібні attribute, value" % (where, j))
            elif f.get("source") not in ids:
                errs.append("%s.facts[%d]: source %s не в sources" % (where, j, f.get("source")))
            elif any(_s(f.get(k)) and not _DAY.match(_s(f.get(k))) for k in ("valid_from", "valid_to", "as_of")):
                errs.append("%s.facts[%d]: valid_from, valid_to, as_of — день YYYY-MM-DD" % (where, j))
        for j, c in enumerate(e.get("claims") or []):
            if not isinstance(c, dict) or not _s(c.get("text")) or c.get("source") not in ids:
                errs.append("%s.claims[%d]: потрібні text і source із sources" % (where, j))
    for i, q in enumerate(doc.get("questions") or []):
        if not isinstance(q, dict) or not _s(q.get("text")):
            errs.append("questions[%d]: потрібен text" % i)
        elif any(s not in ids for s in q.get("searched") or []):
            errs.append("questions[%d]: searched — id із sources" % i)
    for e in ents:
        if isinstance(e, dict):
            for k in e.get("links") or []:
                if k not in keys:
                    errs.append("entities[%s].links: %s не серед сутностей" % (e.get("key"), k))
    return errs


# ------------------------------------------------------------------ the text of a note
def _line(v):
    """Read text as one line of a note: no line breaks, no comment markers (a region's begin or end never comes from
    a source), and a source's own «CONFLICT:» quoted, so only the writer makes a conflict mark."""
    t = re.sub(r"\s+", " ", str(v if v is not None else "")).replace("<!--", "‹!--").replace("-->", "--›").strip()
    return "«%s»" % t if ci.CONFLICT_MARK.match("- " + t) else t


def _cite(src, as_of=None):
    return "[%s|%s]" % (cnz._safe_label(_line(src["title"])), _s(as_of) or src["as_of"])


def _groups(facts):
    """{(attribute, period key, basis): [facts]} in their order."""
    out = collections.OrderedDict()
    for f in facts:
        out.setdefault((_s(f["attribute"]), cf.period_key(f.get("period")), cf._same(f.get("basis"))), []).append(f)
    return out


def _value(f, today):
    v = cnz._safe_label(_line(f["value"]))
    if cf.superseded(f, today):
        return "було %s до %s" % (v, f["valid_to"])
    if cf.pending(f, today):
        return "буде %s з %s" % (v, f["valid_from"])
    return v


def _fact_rows(facts, srcs, today=None):
    """(table lines, conflict lines, {attribute: the one current fact} for the frontmatter). A fact past its
    `valid_to` or before its `valid_from` is shown as such and never conflicts (ctx_facts.current)."""
    table, conflicts, single = [], [], {}
    for (attr, _, _), every in _groups(facts).items():
        for f in every:
            table.append("| %s | %s | %s | %s | %s |" % (cnz._safe_label(_line(attr)), _value(f, today),
                                                         cnz._safe_label(_line(f.get("period"))) or "—",
                                                         cnz._safe_label(_line(f.get("basis"))) or "—",
                                                         _cite(srcs[f["source"]], f.get("as_of"))))
        fs = [f for f in every if cf.current(f, today)]
        if not fs:
            continue
        values = list(dict.fromkeys(cf._same(f["value"]) for f in fs))
        if len(values) > 1:
            first = {}
            for f in fs:
                first.setdefault(cf._same(f["value"]), f)
            sides = " vs ".join("%s %s" % (_line(f["value"]), _cite(srcs[f["source"]], f.get("as_of")))
                                for f in first.values())
            what = "%s%s%s" % (_line(attr), (" " + _line(fs[0].get("period"))) if _s(fs[0].get("period")) else "",
                               (" (база: %s)" % _line(fs[0].get("basis"))) if _s(fs[0].get("basis")) else "")
            conflicts.append("- CONFLICT: %s — %s — котре правильне, вирішуєш ти" % (what, sides))
        elif attr in ci.FACT_FIELDS and attr not in single:
            single[attr] = fs[-1]
    return table, conflicts, single


def _link(paths, key, titles):
    return "[[%s|%s]]" % (cnz._link_target(paths[key]), cnz._safe_label(_line(titles[key])))


def _question(q, srcs):
    where = ", ".join(cnz._safe_label(_line(srcs[s]["title"])) for s in q.get("searched") or [] if s in srcs)
    return "- [ ] %s%s%s" % (_line(q["text"]), " НЕРОЗВ'ЯЗНЕ" if q.get("unresolvable") else "",
                              (" — шукав: " + where) if where else "")


def entity_body(e, srcs, paths, titles, questions, today=None):
    table, conflicts, _ = _fact_rows(e.get("facts") or [], srcs, today)
    parts = []
    if table or conflicts:
        parts.append("## Факти\n\n| Атрибут | Значення | Період | База | Джерело |\n|---|---|---|---|---|\n"
                     + "\n".join(table) + "\n" + (("\n" + "\n".join(conflicts) + "\n") if conflicts else ""))
    claims = [c for c in e.get("claims") or []]
    if claims:
        parts.append("## Що відомо\n\n" + "".join("- %s %s\n" % (_line(c["text"]), _cite(srcs[c["source"]], c.get("as_of")))
                                                  for c in claims))
    links = [k for k in dict.fromkeys(e.get("links") or []) if k in paths and k != e["key"]]
    if links:
        parts.append("## Пов'язане\n\n" + "".join("- %s\n" % _link(paths, k, titles) for k in links))
    if questions:
        parts.append("## Відкриті питання\n\n" + "".join(_question(q, srcs) + "\n" for q in questions))
    used = list(dict.fromkeys([f["source"] for f in e.get("facts") or []] + [c["source"] for c in claims]))
    if used:
        parts.append("## Джерела\n\n" + "".join("- %s — %s, станом на %s\n" % (
            cnz._safe_label(_line(srcs[s]["title"])), _line(srcs[s]["ref"]), srcs[s]["as_of"]) for s in used))
    body = "\n".join(parts)
    picture = [_line(x) for x in e.get("picture") or [] if _s(x)]
    if picture or len(body) > ci.PICTURE_CHARS:
        if not picture:                          # a long note opens with what holds now, from its own facts
            _, conflicts, single = _fact_rows(e.get("facts") or [], srcs, today)
            picture = ["%s: %s %s" % (a, _line(f["value"]), _cite(srcs[f["source"]], f.get("as_of"))) for a, f in single.items()]
            picture += [c[2:] for c in conflicts]
            picture += ["%s %s" % (_line(c["text"]), _cite(srcs[c["source"]], c.get("as_of"))) for c in claims[:3]]
        body = "## Поточна картина\n\n" + "".join("- %s\n" % x for x in picture[:7]) + "\n" + body
    return body


def entity_frontmatter(e, name, slug, today, srcs):
    kind = _s(e.get("kind")).lower()
    fm = ["type: %s" % KINDS[kind], "created: %s" % today, "id: wiki.%s.%s" % (slug, e["key"]),
          "wiki: %s" % json.dumps(_s(name), ensure_ascii=False)]
    aliases = [_s(a) for a in e.get("aliases") or [] if _s(a)]
    if aliases:
        fm.append("aliases: %s" % json.dumps(aliases, ensure_ascii=False))
    _, _, single = _fact_rows(e.get("facts") or [], srcs, today)
    for attr, f in single.items():               # one value per attribute: ctx entity and ctx audit read it
        fm.append("%s: %s" % (attr, json.dumps(str(f["value"]), ensure_ascii=False)))
        if _s(f.get("period")):
            fm.append("%s_period: %s" % (attr, json.dumps(_s(f["period"]), ensure_ascii=False)))
        if _s(f.get("basis")):
            fm.append("%s_basis: %s" % (attr, json.dumps(_s(f["basis"]), ensure_ascii=False)))
        fm.append("%s_updated: %s" % (attr, _s(f.get("as_of")) or srcs[f["source"]]["as_of"]))
    return "---\n" + "\n".join(fm) + "\n---\n"


def index_body(doc, ents, paths, titles, srcs, today=None):
    inbound = collections.Counter(k for e in ents for k in dict.fromkeys(e.get("links") or []) if k != e["key"])
    top = sorted(ents, key=lambda e: (-inbound[e["key"]], titles[e["key"]].casefold()))[:START]
    out = ["## З чого почати\n\n" + "".join("- %s%s\n" % (_link(paths, e["key"], titles),
                                                         (" — посилань %d" % inbound[e["key"]]) if inbound[e["key"]] else "")
                                            for e in top)]
    by = collections.OrderedDict((k, []) for k in KIND_TITLES)
    for e in ents:
        by[_s(e["kind"]).lower()].append(e)
    for kind, es in by.items():
        if es:
            out.append("## %s\n\n" % KIND_TITLES[kind] + "".join(
                "- %s\n" % _link(paths, e["key"], titles) for e in sorted(es, key=lambda e: titles[e["key"]].casefold())))
    conflicts = sum(len(_fact_rows(e.get("facts") or [], srcs, today)[1]) for e in ents)
    qs = [q for q in doc.get("questions") or []]
    if qs:
        out.append("## Відкриті питання\n\n" + "".join(
            _question(q, srcs) + ("" if not q.get("entity") or q["entity"] not in paths
                                  else " (%s)" % _link(paths, q["entity"], titles)) + "\n" for q in qs))
    read = doc.get("read") if isinstance(doc.get("read"), dict) else {}
    line = "Джерел: %d. Суперечностей: %d." % (len(srcs), conflicts)
    if isinstance(read.get("planned"), int) and isinstance(read.get("read"), int):
        line += " Прочитано %d з %d." % (read["read"], read["planned"])
    out.append("## Джерела\n\n" + line + "\n\n" + "".join(
        "- %s — %s, станом на %s\n" % (cnz._safe_label(_line(s["title"])), _line(s["ref"]), s["as_of"])
        for s in srcs.values())
        + "".join("- не прочитано: %s\n" % cnz._safe_label(_line(x)) for x in read.get("not_read") or [] if _s(x)))
    return "\n".join(out)


# ------------------------------------------------------------------ the plan
def _root(sctx):
    roots = ca.own_roots(sctx)
    return roots[0] if roots else (None, None)


def plan(sctx, doc, today=None):
    """{rows, files, skipped, errors, code, stats, read} — the notes the rows make and what each write would do."""
    today = cnz._day(today)
    res = {"rows": [], "files": {}, "skipped": {}, "errors": validate(doc), "code": None, "stats": {}, "texts": {}}
    root_rel, root_disk = _root(sctx)
    if root_disk is None:
        res["errors"].append("немає вейлта з текою плагіна в local-context.md")
    if res["errors"]:
        return res
    folder = safe_folder(doc["folder"])
    base = "%s/%s" % (root_rel, folder) if root_rel else folder
    slug = re.sub(r"[^a-z0-9]+", "-", folder.casefold()).strip("-") or "wiki"
    srcs = collections.OrderedDict((s["id"], s) for s in doc["sources"])
    ents = doc["entities"]
    titles = {e["key"]: _s(e["title"]) for e in ents}
    paths, taken = {}, {INDEX.casefold()}
    for e in ents:
        name = file_name(e["title"])
        if name.casefold() in taken:
            name = "%s (%s)" % (name, e["key"])
        taken.add(name.casefold())
        paths[e["key"]] = "%s/%s.md" % (base, name)
    qs = collections.defaultdict(list)
    for q in doc.get("questions") or []:
        if q.get("entity") in paths:
            qs[q["entity"]].append(q)
    want = [(paths[e["key"]], entity_frontmatter(e, doc["name"], slug, today, srcs),
             entity_body(e, srcs, paths, titles, qs[e["key"]], today), e["key"]) for e in ents]
    want.append(("%s/%s.md" % (base, INDEX), "---\ntype: moc\ncreated: %s\nid: wiki.%s.index\nwiki: %s\n---\n"
                 % (today, slug, json.dumps(_s(doc["name"]), ensure_ascii=False)),
                 index_body(doc, ents, paths, titles, srcs, today), None))
    skipped = collections.defaultdict(list)
    n = 0
    for rel, fm, body, key in want:
        disk = cnz._disk(sctx, rel)
        if not disk:
            skipped[cnz.NOT_WRITTEN % "не в теці плагіна"].append(rel)
            continue
        if not os.path.lexists(disk):
            text = fm + "# %s\n\n" % _line(titles[key] if key else doc["name"]) + cnz._region_text(REGION, body)
            n += 1
            res["rows"].append({"n": n, "path": rel, "op": "create", "entity": key,
                                "sha": cnz._sha(text.encode("utf-8"))})
            res["files"][rel] = None
            res["texts"][rel] = text
            continue
        try:
            if ci.is_dataless(disk):
                raise ValueError
            data = cs.read_bytes(disk)
            cur = data.decode("utf-8")
        except (OSError, ValueError, cs.StoreError):
            skipped[SKIP_UNREAD].append(rel)
            continue
        if cnz._region_body(cur, REGION) is None:
            skipped[SKIP_MINE].append(rel)
            continue
        text = cnz._set_region(cur, REGION, body)
        if text == cur:
            skipped[SKIP_SAME].append(rel)
            continue
        n += 1
        res["rows"].append({"n": n, "path": rel, "op": "update", "entity": key, "sha": cnz._sha(text.encode("utf-8"))})
        res["files"][rel] = cnz._sha(data)
        res["texts"][rel] = text
    res["skipped"] = dict(skipped)
    res["stats"] = {"entities": len(ents), "sources": len(srcs), "questions": len(doc.get("questions") or []),
                    "conflicts": sum(len(_fact_rows(e.get("facts") or [], srcs, today)[1]) for e in ents),
                    "folder": base}
    res["code"] = hashlib.sha1(json.dumps([res["rows"], res["files"]], sort_keys=True, ensure_ascii=False)
                               .encode("utf-8")).hexdigest()[:8]
    return res


# ------------------------------------------------------------------ the write
def apply(sctx, p, snapshot, journal, now):
    """Write plan `p` (its code checked by the caller): a file must still be what the plan read (else skipped); one
    snapshot of the files it changes; one journal line {op vault-wiki, snapshot, notes}. Returns {written, skipped,
    snapshot}."""
    skipped, ready = collections.defaultdict(list), []
    for r in p["rows"]:
        rel = r["path"]
        disk = cnz._disk(sctx, rel)
        want = p["files"].get(rel)
        if want is None:
            if os.path.lexists(disk):
                skipped[cnz.MOVED].append(rel)
                continue
            ready.append((r, disk, None))
            continue
        try:
            data = cs.read_bytes(disk)
        except (OSError, cs.StoreError):
            skipped[cnz.MOVED].append(rel)
            continue
        if cnz._sha(data) != want:
            skipped[cnz.MOVED].append(rel)
            continue
        ready.append((r, disk, data))
    if not ready:
        return {"written": [], "skipped": dict(skipped), "snapshot": None}
    snap = snapshot([(r["path"], disk) for r, disk, data in ready if data is not None])
    written, notes = [], []
    try:
        for r, disk, data in ready:
            new = p["texts"][r["path"]]
            try:
                if data is None:
                    cnz.create_note(disk, new)
                else:
                    if cnz._sha(cs.read_bytes(disk)) != cnz._sha(data):
                        skipped[cnz.MOVED].append(r["path"])
                        continue
                    cbr.write_note(disk, new, original=data)
            except FileExistsError:
                skipped[cnz.MOVED].append(r["path"])
                continue
            except cs.PathRefused as e:
                skipped[cnz.NOT_WRITTEN % e].append(r["path"])
                continue
            except OSError as e:
                skipped[cnz.NOT_WRITTEN % (e.strerror or e)].append(r["path"])
                continue
            written.append(r)
            notes.append(dict({"path": r["path"], "line": "", "before": cnz._sha(data) if data is not None else None,
                               "after": cnz._sha(new.encode("utf-8"))}, **({"created": True} if data is None else {})))
    finally:
        if notes:
            journal({"ts": now, "op": OP, "ids": [], "source": "ctx-vault-wiki", "reason": "", "snapshot": snap,
                     "notes": notes})
    return {"written": written, "skipped": dict(skipped), "snapshot": snap}


# ------------------------------------------------------------------ the lines
def render(p, written=False):
    if p.get("errors"):
        return "вікі: рядки не прийнято —\n" + "".join("  %s\n" % e for e in p["errors"])
    s = p["stats"]
    out = ["вікі в %s: сутностей %d, джерел %d, суперечностей %d, відкритих питань %d\n"
           % (s["folder"], s["entities"], s["sources"], s["conflicts"], s["questions"])]
    for r in p["rows"]:
        out.append("  %d. %s %s\n" % (r["n"], "+" if r["op"] == "create" else "~", r["path"]))
    for why, paths in p["skipped"].items():
        out.append("  пропущено (%s): %s\n" % (why, ", ".join(paths[:5]) + (" · ще %d" % (len(paths) - 5) if len(paths) > 5 else "")))
    if written:
        out.append("записано: %d\n" % len(p["rows"]))
    elif p["rows"]:
        out.append("код звіту: %s — записати: ctx vault wiki --rows <файл> --apply --code %s\n" % (p["code"], p["code"]))
    else:
        out.append("записувати нічого\n")
    return "".join(out)
