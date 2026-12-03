#!/usr/bin/env python3
"""Answer evals (since v4.18.0): how right and how dear an answer is — from the base against from the raw documents.

Not shipped to the plugin's users — a tool of an acceptance run in a Claude Code session, as search_agent_eval.py is.
It holds no data of any organisation: every question, point and source comes from the golden set named by --golden
(schema answer-golden/1), every answer from the files an answering agent wrote. The method is testing/answer-evals.md.

  build --out DIR
      The two arms on the fictional corpus of testing/fixtures/answers/: DIR/raw/ (the raw documents) and a scratch
      HOME and vault (the vault of testing/fixtures/audit/) with the wiki `ctx vault wiki` writes from wiki-rows.json —
      a dry run, then --apply with its code. Writes DIR/arms.json {arm: {root, home?, context?}} and prints it.

  prepare --golden G --out DIR [--batch 12]
      The questions alone, in batches DIR/questions-001.json, … — a JSON list of {q}. Never the answers: no point, no
      source, no class in a batch. An answering agent per arm and batch follows the brief of its arm (answer-evals.md)
      and writes {q: answer} to a JSON file of that arm's folder.

  score --golden G --arm NAME ANSWERS ROOT [--arm …] [--json]
      Reads every *.json of ANSWERS: {q: {"answer": text, "cited": [id|ref], "read": [path], "nothing": bool,
      "calls": n, "tokens": n, "extra_chars": n, "judge_ok": bool}} — only `answer` is required. A path of `read` is
      relative to ROOT (the vault for the base, the raw folder for the raw arm); the harness measures it, never the
      agent. Prints a block per arm (a table side by side when there are two) and ends with `SCORE {json}`:
        correct        the share of the rows with an answer where every `must` point is said, no `must_not` is, and
                       the agent did not give up — a `must_not` said beside every `must` point is context, not wrong
                       (since v4.22.0)
        correct_cited  …and a source of the row is cited: in `cited`, or its title named in the answer's text
        judged         `correct`, with an answer's `judge_ok` (an LM judge's verdict on a paraphrase) where it has one
        points         the share of every `must` point said, over the rows with an answer
        empty_clean    the share of the empty rows (class порожній) answered «нічого» with no `must_not` said
        wrong          rows that said a `must_not`; gave_up: rows with an answer answered «нічого»
        chars          the characters an answer cost: each file of `read` once, cut at 20 000 as `ctx search --get`
                       cuts it, plus `extra_chars` (the search lists and grep lines the runner counted) — median, total
        calls, tokens  medians of what the runner recorded, with how many rows had them
        by_class       {class: [correct, rows]}; missing: the rows of the set with no answer

The report names no path: a read it could not measure is a count (the paths are in --json, which also holds the
questions — never for a real vault). Exit 0, or 3 on a golden set or an answers file this harness does not take (the reason printed). Stdlib only; run
from the repo root.
"""
import argparse
import glob
import json
import os
import re
import shutil
import statistics
import sys
import unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import ctx_common as cc  # noqa: E402

SCHEMA = "answer-golden/1"
EMPTY = "порожній"
CAP = 20000
BATCH = 12
FIXTURE = os.path.join(ROOT, "testing", "fixtures", "answers")
_SCHEMA_LINE = re.compile(r"^schema:\s*(?P<v>\S+)\s*$")
_ROW_KEYS = {"q", "class", "must", "must_not", "sources", "added", "note"}
_ANSWER_KEYS = {"answer", "cited", "read", "nothing", "calls", "tokens", "extra_chars", "judge_ok"}


# ------------------------------------------------------------------ text
def N(s):
    """A text as it is compared: NFC, lower case, one kind of space and apostrophe, a decimal comma read as a dot,
    no space before %."""
    t = unicodedata.normalize("NFC", str(s or "")).lower()
    t = re.sub(r"[    ]", " ", t)
    t = re.sub(r"[’ʼ`ʹ]", "'", t)
    t = re.sub(r"(\d),(\d)", r"\1.\2", t)
    t = re.sub(r"(\d)\s+%", r"\1%", t)
    return re.sub(r"\s+", " ", t).strip()


def _alt_re(alt):
    """One spelling of a point as a pattern: a number never matches inside a longer one (`4%` is not in `3.4%`, `14%`)."""
    a = N(alt)
    lead = r"(?<![0-9.])" if a[:1].isdigit() else ""
    tail = r"(?![0-9])" if a[-1:].isdigit() else ""
    return re.compile(lead + re.escape(a) + tail)


def said(point, text):
    """Whether a point (spellings split by `|`) is in an answer's text."""
    t = N(text)
    return any(_alt_re(alt).search(t) for alt in str(point).split("|") if alt.strip())


# ------------------------------------------------------------------ the golden set
def load_golden(path):
    """(rows, sources) of a golden set: rows {q, class, must, must_not, sources, added, note}, sources {id: ref}.
    A row needs `q` and `class`; a row of class порожній has no `must` and no `sources`, every other row has both;
    a source a row names must be listed. ValueError naming the file and the row otherwise."""
    with open(path, encoding="utf-8-sig") as f:
        text = f.read()
    where = os.path.basename(path)
    schema = None
    for raw in text.replace("\r\n", "\n").split("\n"):
        m = _SCHEMA_LINE.match(raw)
        if m:
            schema = m.group("v").strip("'\"")
            break
    if schema != SCHEMA:
        raise ValueError("%s: schema is %r, not %r" % (where, schema, SCHEMA))
    try:
        srcs = cc.read_yaml_records(text, "sources")
        recs = cc.read_yaml_records(text, "questions")
    except ValueError as e:
        raise ValueError("%s: %s" % (where, e))
    sources = {}
    for s in srcs:
        if not s.get("id") or not s.get("ref"):
            raise ValueError("%s: a source needs id and ref" % where)
        sources[str(s["id"])] = str(s["ref"])
    rows, seen = [], set()
    for i, rec in enumerate(recs, 1):
        name = "%s: row %d" % (where, i)
        unknown = set(rec) - _ROW_KEYS
        if unknown:
            raise ValueError("%s: unknown key %s" % (name, ", ".join(sorted(unknown))))
        q = str(rec.get("q") or "").strip()
        cls = str(rec.get("class") or "").strip()
        if not q or not cls:
            raise ValueError("%s: q and class are required" % name)
        if N(q) in seen:
            raise ValueError("%s: the question %r twice" % (name, q))
        seen.add(N(q))
        row = {"q": q, "class": cls}
        for k in ("must", "must_not", "sources"):
            v = rec.get(k) or []
            row[k] = [str(x) for x in (v if isinstance(v, list) else [v]) if str(x).strip()]
        if cls == EMPTY and (row["must"] or row["sources"]):
            raise ValueError("%s: a row of class %s has no must and no sources" % (name, EMPTY))
        if cls != EMPTY and not (row["must"] and row["sources"]):
            raise ValueError("%s: must and sources are required (only a row of class %s has none)" % (name, EMPTY))
        bad = [s for s in row["sources"] if s not in sources]
        if bad:
            raise ValueError("%s: source %s is not listed under sources" % (name, ", ".join(bad)))
        rows.append(row)
    if not rows:
        raise ValueError("%s: no questions" % where)
    return rows, sources


# ------------------------------------------------------------------ build and prepare
def build(out):
    """The two arms of the fixture corpus under `out` (see the module doc). Returns the arms."""
    sys.path.insert(0, os.path.join(ROOT, "testing"))
    from ctx_vaultenv import VaultEnv  # noqa: E402 — a test helper, imported only here
    out = os.path.abspath(out)
    os.makedirs(out, exist_ok=True)
    raw = os.path.join(out, "raw")
    if os.path.exists(raw):
        raise ValueError("%s exists — build into an empty folder" % raw)
    shutil.copytree(os.path.join(FIXTURE, "raw"), raw)
    env = VaultEnv(os.path.join(out, "base"))
    rc, text, _ = env.run("migrate", "--apply")
    if rc != 0:
        raise ValueError("ctx migrate --apply: exit %s\n%s" % (rc, text[-600:]))
    rows = os.path.join(FIXTURE, "wiki-rows.json")
    rc, text, res = env.run("vault", "wiki", "--rows", rows, "--json")
    if rc != 0 or not res or not res.get("code"):
        raise ValueError("ctx vault wiki (dry run): exit %s\n%s" % (rc, text[-600:]))
    rc, text, _ = env.run("vault", "wiki", "--rows", rows, "--apply", "--code", res["code"], "--json")
    if rc != 0:
        raise ValueError("ctx vault wiki --apply: exit %s\n%s" % (rc, text[-600:]))
    arms = {"base": {"root": env.vault, "home": env.home, "context": env.ctx}, "raw": {"root": raw}}
    with open(os.path.join(out, "arms.json"), "w", encoding="utf-8") as f:
        json.dump(arms, f, ensure_ascii=False, indent=1)
        f.write("\n")
    return arms


def prepare(golden, out, batch=BATCH):
    rows, _ = load_golden(golden)
    os.makedirs(out, exist_ok=True)
    batch = max(1, int(batch))
    files = []
    for k in range(0, len(rows), batch):
        name = os.path.join(out, "questions-%03d.json" % (k // batch + 1))
        with open(name, "w", encoding="utf-8") as f:
            json.dump([{"q": r["q"]} for r in rows[k:k + batch]], f, ensure_ascii=False, indent=1)
            f.write("\n")
        files.append(name)
    return files


# ------------------------------------------------------------------ score
def _answers(folder):
    out = {}
    names = sorted(glob.glob(os.path.join(folder, "*.json")))
    if not names:
        raise ValueError("%s: no answers (*.json)" % folder)
    for name in names:
        with open(name, encoding="utf-8") as f:
            try:
                data = json.load(f)
            except ValueError as e:
                raise ValueError("%s: not JSON (%s)" % (name, e))
        if not isinstance(data, dict):
            raise ValueError("%s: not an object {q: answer}" % name)
        for q, a in data.items():
            where = "%s: the answer for %r" % (os.path.basename(name), q)
            if not isinstance(a, dict) or not isinstance(a.get("answer"), str):
                raise ValueError("%s needs a text `answer`" % where)
            unknown = set(a) - _ANSWER_KEYS
            if unknown:
                raise ValueError("%s: unknown key %s" % (where, ", ".join(sorted(unknown))))
            for k in ("cited", "read"):
                if not isinstance(a.get(k) or [], list):
                    raise ValueError("%s: %s is not a list" % (where, k))
            for k in ("calls", "tokens", "extra_chars"):
                v = a.get(k)
                if v is not None and (not isinstance(v, int) or isinstance(v, bool) or v < 0):
                    raise ValueError("%s: %s is not a whole number ≥ 0" % (where, k))
            if N(q) in out:
                raise ValueError("%s: answered twice" % where)
            out[N(q)] = a
    return out


TITLE_MIN = 4       # a source's title named in an answer's text counts as its citation from this many characters


def _cites(cited, ids, sources, text=""):
    """Whether the answer cites one of the sources `ids`: one of `cited` names it by id, by ref, or by the ref's file
    name — or (since v4.22.0) the answer's `text` names the source's title, the ref's file name without its extension,
    as a brief asks («every value with its source note and day») and as a wiki writes it (`[<title>|<day>]`). A base
    arm cites the wiki note it read; the title of the raw document behind the value is in its text."""
    names, titles = set(), set()
    for i in ids:
        ref = sources[i]
        base = os.path.basename(ref)
        title = N(os.path.splitext(base)[0])
        names |= {N(i), N(ref), N(base), title}
        if len(title) >= TITLE_MIN:
            titles.add(title)
    for c in cited or []:
        c = N(c).strip("[]")
        c = c.split("|", 1)[0].strip()
        if c in names or N(os.path.basename(c)) in names or N(os.path.splitext(os.path.basename(c))[0]) in names:
            return True
    t = N(text)
    return any(title in t for title in titles)


def _wrong(row, text, hits):
    """The `must_not` statements an answer makes wrong (since v4.22.0): one said counts only where it stands in for the
    answer — on an empty row always, elsewhere when a `must` point is missing. A right answer that also names the value
    a `must_not` holds as context («18%, у вересні було 16%»; «4%, була 5%») is not wrong."""
    said_ = [p for p in row["must_not"] if said(p, text)]
    if row["class"] == EMPTY or not all(hits):
        return said_
    return []


def _chars(read, root, cache):
    """(characters, unknown paths) of the files an answer read: each once, cut at CAP; a path outside `root` or
    missing is unknown and costs nothing."""
    total, unknown, seen = 0, [], set()
    real = os.path.realpath(root)
    for p in read or []:
        p = str(p).split("#", 1)[0].split(" › ", 1)[0].strip()
        full = os.path.realpath(p if os.path.isabs(p) else os.path.join(root, p))
        if full in seen:
            continue
        seen.add(full)
        if os.path.commonpath([real, full]) != real or not os.path.isfile(full):
            unknown.append(p)
            continue
        if full not in cache:
            with open(full, encoding="utf-8", errors="replace") as f:
                cache[full] = min(len(f.read()), CAP)
        total += cache[full]
    return total, unknown


def _share(k, n):
    return k / n if n else None


def _median(xs):
    return statistics.median(xs) if xs else None


def score_arm(rows, sources, folder, root):
    answers = _answers(folder)
    cache = {}
    full = correct = cited_ok = judged = points = points_n = 0
    empty = clean = wrong = gave_up = 0
    chars, calls, tokens, unknown, missing, per_row = [], [], [], [], [], []
    by_class = {}
    for row in rows:
        a = answers.get(N(row["q"]))
        if a is None:
            missing.append(row["q"])
            continue
        text = a["answer"]
        nothing = bool(a.get("nothing"))
        hits = [said(p, text) for p in row["must"]]
        bad = _wrong(row, text, hits)
        c, unk = _chars(a.get("read"), root, cache)
        c += int(a.get("extra_chars") or 0)
        chars.append(c)
        unknown += unk
        if a.get("calls") is not None:
            calls.append(a["calls"])
        if a.get("tokens") is not None:
            tokens.append(a["tokens"])
        wrong += bool(bad)
        cls = by_class.setdefault(row["class"], [0, 0])
        cls[1] += 1
        if row["class"] == EMPTY:
            empty += 1
            ok = nothing and not bad
            clean += ok
            cls[0] += ok
            judged += ok
            per_row.append({"q": row["q"], "class": row["class"], "ok": ok, "nothing": nothing, "bad": bad, "chars": c})
            continue
        full += 1
        points += sum(hits)
        points_n += len(hits)
        ok = all(hits) and not bad and not nothing
        cites = _cites(a.get("cited"), row["sources"], sources, text)
        correct += ok
        cited_ok += ok and cites
        judged += a["judge_ok"] if isinstance(a.get("judge_ok"), bool) else ok
        gave_up += nothing
        cls[0] += ok
        per_row.append({"q": row["q"], "class": row["class"], "ok": ok, "cited": cites, "nothing": nothing,
                        "missed": [p for p, h in zip(row["must"], hits) if not h], "bad": bad, "chars": c})
    answered = full + empty
    return {"correct": _share(correct, full), "correct_cited": _share(cited_ok, full),
            "judged": _share(judged, answered), "points": _share(points, points_n),
            "empty_clean": _share(clean, empty), "wrong": wrong, "gave_up": gave_up,
            "rows": full, "empty": empty, "correct_n": correct, "empty_clean_n": clean,
            "chars_median": _median(chars), "chars_total": sum(chars),
            "calls_median": _median(calls), "calls_n": len(calls),
            "tokens_median": _median(tokens), "tokens_n": len(tokens),
            "unknown_reads": unknown, "by_class": by_class, "missing": len(missing), "missing_q": missing,
            "per_row": per_row}


def score(golden, arms):
    rows, sources = load_golden(golden)
    out = {}
    for name, folder, root in arms:
        if name in out:
            raise ValueError("arm %s twice" % name)
        if not os.path.isdir(root):
            raise ValueError("arm %s: root %s is not a folder" % (name, root))
        out[name] = score_arm(rows, sources, folder, root)
    return out


# ------------------------------------------------------------------ report
def _pct(x):
    return "—" if x is None else "%.0f%%" % (100 * x)


def _num(x):
    return "—" if x is None else ("%d" % x if float(x).is_integer() else "%.1f" % x)


LINES = [("correct", "правильні", _pct), ("correct_cited", "правильні з джерелом", _pct),
         ("judged", "із суддею", _pct), ("points", "пункти", _pct), ("empty_clean", "чесне «нічого»", _pct),
         ("wrong", "хибні", _num), ("gave_up", "здались", _num), ("chars_median", "символів на відповідь (медіана)", _num),
         ("chars_total", "символів усього", _num), ("calls_median", "викликів (медіана)", _num),
         ("tokens_median", "токенів (медіана)", _num)]


def report(res):
    names = list(res)
    lines = ["| | " + " | ".join(names) + " |", "|---|" + "---|" * len(names)]
    for key, label, fmt in LINES:
        lines.append("| %s | %s |" % (label, " | ".join(fmt(res[n][key]) for n in names)))
    classes = sorted({c for n in names for c in res[n]["by_class"]})
    for c in classes:
        cells = []
        for n in names:
            k = res[n]["by_class"].get(c)
            cells.append("%d з %d" % (k[0], k[1]) if k else "—")
        lines.append("| клас «%s» | %s |" % (c, " | ".join(cells)))
    if len(names) == 2:
        a, b = (res[n]["chars_total"] for n in names)
        if a:
            lines.append("")
            lines.append("ціна: %s читає %.1f× від %s" % (names[1], b / a, names[0]))
    for n in names:
        r = res[n]
        if r["missing"]:
            lines.append("%s: без відповіді %d" % (n, r["missing"]))
        if r["unknown_reads"]:      # a count only: a path of a real vault never leaves the report (since v4.22.0)
            lines.append("%s: не знайдено для ціни %d шляхів (вони — у --json)" % (n, len(r["unknown_reads"])))
    return "\n".join(lines)


def main(argv=None):
    p = argparse.ArgumentParser(prog="answer_eval", description=__doc__.split("\n\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    sp = sub.add_parser("build")
    sp.add_argument("--out", required=True)
    sp = sub.add_parser("prepare")
    sp.add_argument("--golden", required=True)
    sp.add_argument("--out", required=True)
    sp.add_argument("--batch", type=int, default=BATCH)
    sp = sub.add_parser("score")
    sp.add_argument("--golden", required=True)
    sp.add_argument("--arm", nargs=3, action="append", required=True, metavar=("NAME", "ANSWERS", "ROOT"))
    sp.add_argument("--json", action="store_true")
    a = p.parse_args(argv)
    try:
        if a.cmd == "build":
            print(json.dumps(build(a.out), ensure_ascii=False, indent=1))
            return 0
        if a.cmd == "prepare":
            for name in prepare(a.golden, a.out, a.batch):
                print(name)
            return 0
        res = score(a.golden, a.arm)
    except (OSError, ValueError) as e:
        print("answer_eval: %s" % e)
        return 3
    print(report(res))
    if not a.json:
        for r in res.values():
            r.pop("per_row", None)
    print("SCORE " + json.dumps(res, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
