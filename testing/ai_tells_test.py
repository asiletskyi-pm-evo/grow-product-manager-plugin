#!/usr/bin/env python3
"""TC-tells-4290 — scripts/ai_tells.py, the tells of AI-written text (v4.29.0, references/ai-tells.md).

Fictional «Zorg» texts written to a temp folder:
- the phrase tells in Ukrainian and English: a contrast with nobody's claim, a run-up, inflated significance, a
  participle tail, an unnamed authority, chat residue → each found, the verdict `act`;
- never read: frontmatter, a code fence, inline code, a «quote», a "quote", a [label], a link target, a blockquote,
  the Altitude / Confidence lines → nothing found there;
- weak tells: one alone → `weak`; two different ones in one paragraph → `act`; three overused words in one paragraph
  → `act`; a Ukrainian copula dash alone is not a tell, three dashes in one paragraph are;
- formatting: three bold-label items in a row → `bold-labels`, two → nothing; an emoji or Title Case heading →
  `decorative-headings`; a table row's dashes do not count;
- officialese: a seed pair found with its `use`, an inflected form through `*`;
- a plain requirements text → `clean`; `model_tells` lists the reader's tells;
- input: a text or a seed that does not read → exit 2; `schema` names the tells, verdicts and commands;
- check 38: check_protocol is clean on the tree and names a drift in a copy.
Stdlib only; run from the repo root:

  python3 testing/ai_tells_test.py
"""
import json, os, shutil, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, "scripts", "ai_tells.py")
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import ai_tells  # noqa: E402

fails = 0


def ok(cond, name):
    global fails
    print(("PASS " if cond else "FAIL ") + name)
    if not cond:
        fails += 1


def run(*args):
    p = subprocess.run([sys.executable, SCRIPT] + list(args), capture_output=True, text=True)
    line = [l for l in p.stdout.splitlines() if l.startswith("AI_TELLS_RESULT ")]
    return p.returncode, (json.loads(line[-1][len("AI_TELLS_RESULT "):]) if line else {})


def scan_text(tmp, name, text, *extra):
    path = os.path.join(tmp, name)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)
    return run("scan", "--text", path, *extra)


def ids(r):
    return {f["id"] for f in r.get("findings", [])}


tmp = tempfile.mkdtemp(prefix="ai-tells-")
try:
    # 1. phrase tells
    code, r = scan_text(tmp, "strong.md",
                        "Давайте розберемося. Zorg — це не просто кнопка, а новий етап у розвитку продукту.\n\n"
                        "Кнопка з'являється на картці, підкреслюючи довіру. Експерти вважають, що так краще.\n\n"
                        "Сподіваюся, це допоможе!\n\n"
                        "Here's the thing: it's not just a button, it's a shift. I hope this helps.\n")
    found = ids(r)
    ok(code == 0 and r.get("verdict") == "act", "strong tells → act")
    for t in ("staged-runup", "not-x-but-y", "inflated-significance", "participle-tail", "borrowed-authority",
              "chat-residue"):
        ok(t in found, "found %s" % t)
    ok(all(f["act"] for f in r["findings"] if f["strength"] == "strong"), "every strong finding acts")

    # 2. never read
    code, r = scan_text(tmp, "skip.md",
                        "---\ntitle: Давайте розберемося\n---\n"
                        "```\nДавайте розберемося — це не просто код, а код\n```\n"
                        "Текст `давайте розберемося` і «це не просто X, а Y» та \"let's dive in\" і [assumed — експерти вважають].\n"
                        "Посилання [тут](https://example.com/давайте-розберемося).\n\n"
                        "> Сподіваюся, це допоможе — цитата джерела.\n\n"
                        "Altitude: L2 · ↑ serves: — (no linked goal) · ↓ next: — (no product step)\n"
                        "Confidence: likely · most sensitive to: — · would change if: —\n")
    ok(code == 0 and r.get("verdict") == "clean", "quotes, code, frontmatter, labels, links, blockquotes, footer → clean (%s)"
       % sorted(ids(r)))

    # 3. weak tells
    code, r = scan_text(tmp, "weak1.md", "Можливо, це потенційно вплине на конверсію Zorg.\n")
    ok(r.get("verdict") == "weak" and ids(r) == {"stacked-hedges"}, "one weak tell alone → weak")
    code, r = scan_text(tmp, "weak2.md", "Можливо, це потенційно вплине на ключову конверсію Zorg.\n")
    ok(r.get("verdict") == "act", "two different weak tells in one paragraph → act")
    code, r = scan_text(tmp, "weak3.md", "Можливо, це потенційно вплине.\n\nКлючова конверсія Zorg.\n")
    ok(r.get("verdict") == "weak", "two weak tells in two paragraphs → weak")
    code, r = scan_text(tmp, "words.md", "Комплексний і всеосяжний підхід дає ключовий результат.\n")
    ok(r.get("verdict") == "act" and r["counts"].get("ai-words") == 3, "three overused words in one paragraph → act")
    code, r = scan_text(tmp, "copula.md", "Мета — зменшити кількість скарг на Zorg на 10%.\n")
    ok(r.get("verdict") == "clean", "a Ukrainian copula dash alone → clean")
    code, r = scan_text(tmp, "dashes.md", "Блок — це місце — де покупець — бачить питання Zorg.\n")
    ok("dashes" in ids(r), "three dashes in one paragraph → dashes")
    code, r = scan_text(tmp, "table.md", "| FR | Що |\n|---|---|\n| FR-1 | Блок — питання — відповіді — Zorg |\n")
    ok("dashes" not in ids(r), "a table row's dashes do not count")

    # 4. formatting
    code, r = scan_text(tmp, "bold3.md", "- **Швидкість:** швидше.\n- **Безпека:** безпечніше.\n- **Зручність:** зручніше.\n")
    ok("bold-labels" in ids(r), "three bold-label items → bold-labels")
    code, r = scan_text(tmp, "bold2.md", "- **Швидкість:** швидше.\n- **Безпека:** безпечніше.\n- Зручніше.\n")
    ok("bold-labels" not in ids(r), "two bold-label items → nothing")
    code, r = scan_text(tmp, "head.md", "# 🚀 Запуск Zorg\n\nТекст.\n\n## Strategic Negotiations And Partnerships\n\nТекст.\n\n## План запуску\n")
    heads = [f["line"] for f in r["findings"] if f["id"] == "decorative-headings"]
    ok(heads == [1, 5], "an emoji heading and a Title Case heading flagged, a plain one not (%s)" % heads)

    # 5. officialese
    code, r = scan_text(tmp, "off.md", "Ми здійснюємо аналізу даних Zorg у рамках спринту.\n")
    offs = [f for f in r["findings"] if f["id"] == "officialese"]
    ok(len(offs) == 2 and {f["use"] for f in offs} == {"проаналізувати", "під час / у межах"},
       "officialese pairs found through * with their use")

    # 6. a plain text
    code, r = scan_text(tmp, "plain.md",
                        "# Вимоги до блоку питань Zorg\n\nПокупець бачить блок питань під описом товару. Продавець "
                        "отримує сповіщення про нове питання протягом 5 хвилин.\n\n| FR | Вимога |\n|---|---|\n"
                        "| FR-1 | Блок показує 3 останні питання з відповідями |\n")
    ok(r.get("verdict") == "clean" and "reexplain" in r.get("model_tells", []), "a plain requirements text → clean, model tells listed")

    # 7. input
    code, r = run("scan", "--text", os.path.join(tmp, "nope.md"))
    ok(code == 2 and "error" in r, "a text that does not read → exit 2")
    bad = os.path.join(tmp, "bad-seed.yaml")
    with open(bad, "w", encoding="utf-8") as fh:
        fh.write("phrases:\n  - avoid: \"x\"\n")
    code, r = run("scan", "--text", os.path.join(tmp, "plain.md"), "--seed", bad)
    ok(code == 2 and "seed" in r.get("error", ""), "a seed entry without use → exit 2")
    code, r = run("schema")
    ok(code == 0 and len(r.get("tells", [])) == len(ai_tells.TELLS) and r.get("verdicts") == list(ai_tells.VERDICTS)
       and r.get("commands") == list(ai_tells.COMMANDS), "schema names the tells, verdicts and commands")

    # 8. check 38
    ok(ai_tells.check_protocol(ROOT) == [], "check_protocol clean on the tree")
    copy = os.path.join(tmp, "tree")
    for rel in ("references/ai-tells.md", "references/artifact-style-gate.md", "agents/artifact-checker.md",
                "skills/knowledge-library/references/glossary-workflows.md", "skills/knowledge-library/SKILL.md",
                "references/communication-frameworks.md", "skills/knowledge-library/references/phrases-seed-uk.yaml"):
        os.makedirs(os.path.dirname(os.path.join(copy, rel)), exist_ok=True)
        shutil.copy(os.path.join(ROOT, rel), os.path.join(copy, rel))
    p = os.path.join(copy, "references/ai-tells.md")
    with open(p, encoding="utf-8") as fh:
        t = fh.read()
    with open(p, "w", encoding="utf-8") as fh:
        fh.write(t.replace("| `dashes` | the dash as the connector for every clause | B | weak | script |",
                           "| `dashes` | the dash as the connector for every clause | B | strong | script |"))
    errs = ai_tells.check_protocol(copy)
    ok(any("catalogue" in e and "dashes" in e for e in errs), "a strength changed in the protocol alone → named")
    os.remove(os.path.join(copy, "references/communication-frameworks.md"))
    ok(any("communication-frameworks.md is missing" in e for e in ai_tells.check_protocol(copy)), "a citing file missing → named")
finally:
    shutil.rmtree(tmp, ignore_errors=True)

print("\n%s" % ("ALL PASS" if not fails else "%d FAILED" % fails))
sys.exit(1 if fails else 0)
