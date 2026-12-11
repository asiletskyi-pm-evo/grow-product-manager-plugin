#!/usr/bin/env python3
"""ai_tells.py — the tells of AI-written text a script can see (references/ai-tells.md, since v4.29.0).

  scan     a draft (a file, never the command line) against the catalogue: every tell this script can find, with
           its line and the words that showed it, and the verdict — `act` (a strong tell, two different weak tells
           in one paragraph, or three overused words in one), `weak` (weak tells alone), `clean`. Quotes, code,
           frontmatter, link targets, square brackets (evidence labels), blockquotes and the Altitude / Confidence
           lines are never read. The officialese tell comes from the seed list
           (skills/knowledge-library/references/phrases-seed-uk.yaml) and names what to write instead. The tells
           only a reader can judge (`found_by: model`) are listed for the model to walk
  schema   the tells, verdicts and commands the protocol must agree with (validate-consistency.sh check 38)

Every command ends with one `AI_TELLS_RESULT {json}` line. Stdlib only (Python 3.9). Exit 0; 2 for a wrong argument
or a file that does not read. Writes nothing.
"""
import argparse, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import note_table as nt  # noqa: E402  — protocol tables
import ctx_common as cc  # noqa: E402  — the seed list's YAML

SEED = os.path.join(ROOT, "skills", "knowledge-library", "references", "phrases-seed-uk.yaml")
VERDICTS = ("clean", "weak", "act")
COMMANDS = ("scan", "schema")
AI_WORDS_ACT = 3            # overused words in one paragraph that act without another tell
DASHES_WEAK = 3             # dashes in one paragraph before it is a tell (a Ukrainian copula dash is grammar)

# (id, group, strength, found_by) — the order of references/ai-tells.md §3
TELLS = (
    ("not-x-but-y", "A", "strong", "script"),
    ("closer", "A", "strong", "script"),
    ("deep-saying", "A", "strong", "script"),
    ("staged-runup", "A", "strong", "script"),
    ("strawman", "A", "strong", "script"),
    ("triad", "B", "strong", "model"),
    ("same-opening", "B", "strong", "model"),
    ("dashes", "B", "weak", "script"),
    ("stacked-hedges", "B", "weak", "script"),
    ("passive-no-actor", "B", "weak", "model"),
    ("ai-words", "C", "weak", "script"),
    ("inflated-significance", "C", "strong", "script"),
    ("vague-link", "C", "weak", "model"),
    ("participle-tail", "C", "strong", "script"),
    ("sales-language", "C", "strong", "script"),
    ("borrowed-authority", "C", "strong", "script"),
    ("avoid-is", "C", "strong", "script"),
    ("bold-labels", "D", "strong", "script"),
    ("decorative-headings", "D", "strong", "script"),
    ("chat-residue", "E", "strong", "script"),
    ("knowledge-limit", "E", "strong", "script"),
    ("heading-echo", "E", "strong", "model"),
    ("about-document", "E", "weak", "script"),
    ("reexplain", "F", "strong", "model"),
    ("officialese", "G", "strong", "script"),
)
STRENGTH = {t[0]: t[2] for t in TELLS}

W = r"(?<!\w)"   # a word starts
E = r"(?!\w)"    # a word ends


def alt(*phrases):
    """One pattern for several phrases: each a regex fragment, matched as whole words."""
    return re.compile(W + "(?:" + "|".join(phrases) + ")" + E, re.I)


# The phrase tells: id → compiled patterns (Ukrainian first, then English). A match is a candidate the model confirms;
# a contrast that corrects a belief the reader holds, or a phrase that carries a fact, stays (ai-tells.md §4).
PHRASES = {
    "not-x-but-y": [
        re.compile(W + r"не\s+(?:просто|лише|тільки|лиш)" + E + r"[^.!?\n]{1,90}?,\s*(?:а|але)" + E, re.I),
        re.compile(W + r"це\s+не\s+[^.!?\n,—–]{1,60}[,—–]\s*(?:а\s+)?це" + E, re.I),
        re.compile(W + r"не\s+про\s+[^.!?\n,—–]{1,60}[,—–]\s*а\s+про" + E, re.I),
        re.compile(W + r"not\s+(?:just|only|merely|simply)" + E + r"[^.!?\n]{1,90}?,?\s*(?:but|it'?s|it\s+is)" + E, re.I),
        re.compile(W + r"it'?s\s+not\s+[^.!?\n,]{1,60},\s*it'?s" + E, re.I),
    ],
    "closer": [
        alt(r"це\s+змінює\s+все", r"і\s+це\s+(?:головне|важливо)", r"ось\s+у\s+чому\s+(?:справа|суть|сила|різниця)",
            r"саме\s+в\s+цьому\s+[ій]\s+полягає", r"варто\s+над\s+цим\s+замислитися", r"просто\s+вдумайтеся",
            r"і\s+це\s+лише\s+початок", r"(?:результат|цифри)\s+говор\w+\s+сам[иі]?\s+за\s+себе",
            r"let\s+that\s+sink\s+in", r"read\s+that\s+again", r"that'?s?\s+(?:is\s+)?the\s+real\s+win",
            r"that\s+distinction\s+matters", r"and\s+that\s+changes\s+everything", r"speaks?\s+for\s+itself"),
        re.compile(r"^\s*(?:Підсумовуючи|Отже,\s+можна\s+сказати|Ultimately|Overall),", re.M),
    ],
    "deep-saying": [
        alt(r"у\s+своїй\s+основі", r"насправді\s+(?:ж\s+)?(?:головне|важливо|важить)", r"справжнє\s+питання",
            r"суть\s+(?:проблеми|питання)\s+(?:в\s+тому|полягає)", r"у\s+корені\s+(?:проблеми|питання)",
            r"серце\s+(?:проблеми|продукту|питання)", r"at\s+its\s+core", r"the\s+real\s+question\s+is",
            r"what\s+really\s+matters", r"the\s+heart\s+of\s+the\s+matter", r"the\s+deeper\s+issue"),
        re.compile(r"[—–]\s*(?:це\s+)?мова\s+\w+|\bis\s+the\s+language\s+of\b", re.I),
    ],
    "staged-runup": [
        alt(r"давайте\s+(?:розберемося|розберемо|розглянемо|заглибимося|подивимося|поговоримо)",
            r"ось\s+що\s+(?:потрібно|варто|треба)\s+знати", r"без\s+зайвих\s+слів", r"скажу\s+чесно",
            r"будьмо\s+чесн\w+", r"ось\s+у\s+чому\s+річ", r"let'?s\s+(?:dive\s+in|explore|break\s+(?:this|it)\s+down)",
            r"here'?s\s+(?:the\s+thing|what\s+you\s+need\s+to\s+know)", r"without\s+further\s+ado", r"real\s+talk",
            r"the\s+(?:hard|tricky|interesting|new)\s+part\s+is"),
        re.compile(r"(?:^|[.!?]\s+)(?:Чесно|Honestly|Look)\?", re.M),
        re.compile(W + r"най(?:цікавіше|складніше|важливіше|головніше)\s*(?:тут\s*)?[—:–]", re.I),
    ],
    "strawman": [
        alt(r"я\s+не\s+кажу,?\s+що", r"не\s+зрозумійте\s+(?:мене\s+)?неправильно", r"може\s+здатися,?\s+що",
            r"спокусливо\s+(?:було\s+б|здається)", r"очевидним\s+рішенням\s+було\s+б", r"хтось\s+(?:може|міг\s+би)\s+сказати",
            r"щоб\s+було\s+зрозуміло", r"i'?m\s+not\s+saying", r"to\s+be\s+clear", r"don'?t\s+get\s+me\s+wrong",
            r"this\s+is\s+not\s+to\s+say", r"a\s+tempting\s+approach", r"one\s+might\s+be\s+tempted", r"you\s+might\s+think"),
        re.compile(r"(?:^|[.!?]\s+)(?:Це\s+не\s+означає,\s+що|Йдеться\s+не\s+про)", re.M),
    ],
    "stacked-hedges": [
        re.compile(W + r"(?:можливо|потенційно|[ій]мовірно|певною\s+мірою|до\s+певної\s+міри|мабуть|теоретично)" + E
                   + r"[^.!?\n]{0,40}?" + W
                   + r"(?:можливо|потенційно|[ій]мовірно|певною\s+мірою|до\s+певної\s+міри|мабуть|теоретично|могл[аио]?\s+б)" + E, re.I),
        re.compile(W + r"(?:could|might|may)\s+(?:potentially|possibly|arguably|perhaps)" + E, re.I),
    ],
    "ai-words": [
        alt(r"ключов\w*", r"комплексн\w*", r"всеосяжн\w*", r"невід'ємн\w*", r"синергі\w*", r"безшовн\w*",
            r"трансформаційн\w*", r"інноваційн\w*", r"динамічн\w*", r"ретельн\w*", r"надзвичайно",
            r"ландшафт\w*", r"гобелен\w*", r"підкреслю\w*",
            r"additionally", r"align\s+with", r"bolstered", r"crucial", r"deep\s+dive", r"delve\w*", r"enduring",
            r"enhance\w*", r"garner\w*", r"interplay", r"intricate\w*", r"intricacies", r"landscape", r"meticulous\w*",
            r"pivotal", r"showcas\w+", r"tapestry", r"testament", r"underscor\w+", r"vibrant", r"robust"),
    ],
    "inflated-significance": [
        alt(r"знаменує(?:\s+собою)?", r"поворотн\w+\s+(?:момент|пункт|точк\w+)", r"відкриває\s+нові\s+(?:горизонти|можливості)",
            r"новий\s+етап\s+(?:у|в)\s+(?:розвитку|історії)", r"важливий\s+крок\s+(?:уперед|вперед|у\s+правильному\s+напрямку)",
            r"майбутнє\s+(?:виглядає|видається)\s+\w+", r"залиша\w+\s+(?:незгладим|помітн)\w+\s+слід",
            r"у\s+(?:сучасному|сьогоднішньому)\s+(?:світі|динамічному)", r"у\s+світі,\s+що\s+(?:швидко\s+|стрімко\s+)?змінюється",
            r"в\s+епоху\s+(?:цифров|штучн)\w+", r"відігра\w+\s+(?:важливу|ключову|вирішальну|значну)\s+роль",
            r"є\s+свідченням", r"є\s+яскравим\s+прикладом", r"наголошу\w+\s+на\s+важливості",
            r"stands\s+as\s+a\s+testament", r"a\s+(?:pivotal|crucial)\s+moment", r"plays?\s+a\s+(?:key|vital|crucial)\s+role",
            r"reflects\s+a\s+broader", r"(?:enduring|lasting)\s+legacy", r"setting\s+the\s+stage\s+for",
            r"evolving\s+landscape", r"indelible\s+mark", r"the\s+future\s+looks\s+bright", r"exciting\s+times\s+ahead",
            r"a\s+step\s+in\s+the\s+right\s+direction"),
        re.compile(W + r"(?:попри|незважаючи\s+на)\s+(?:всі\s+|ці\s+)?(?:виклики|труднощі)[^.!?\n]{0,60}(?:продовжує|залишається)" + E, re.I),
    ],
    "participle-tail": [
        re.compile(r",\s*(?:тим\s+самим\s+)?(?:підкреслюючи|відображаючи|демонструючи|забезпечуючи|сприяючи|символізуючи|"
                   r"формуючи|посилюючи|підтверджуючи|ілюструючи)" + E, re.I),
        re.compile(r",\s*(?:highlighting|underscoring|emphasizing|ensuring|reflecting|symbolizing|contributing\s+to|"
                   r"cultivating|fostering|encompassing|showcasing)" + E, re.I),
    ],
    "sales-language": [
        alt(r"неймовірн\w*", r"вражаюч\w*", r"захоплююч\w*", r"революційн\w*", r"унікальн\w+\s+можливіст\w*",
            r"справжн\w+\s+прорив\w*", r"найкращ\w+\s+у\s+своєму\s+класі", r"у\s+самому\s+серці", r"бездоганн\w*",
            r"nestled", r"breathtaking", r"must-visit", r"stunning", r"renowned", r"groundbreaking", r"in\s+the\s+heart\s+of",
            r"rich\s+(?:cultural|history|heritage)", r"diverse\s+array"),
    ],
    "borrowed-authority": [
        alt(r"експерти\s+(?:вважають|кажуть|зазначають|прогнозують|переконані)", r"дослідження\s+(?:показують|свідчать|доводять)",
            r"за\s+(?:словами|даними|оцінками)\s+(?:експертів|аналітиків|фахівців)", r"як\s+відомо", r"загальновідомо",
            r"багато\s+хто\s+(?:вважає|погоджується)", r"фахівці\s+(?:галузі\s+)?(?:вважають|радять)",
            r"experts\s+(?:believe|argue|say)", r"studies\s+show", r"research\s+shows", r"industry\s+reports",
            r"observers\s+have", r"it\s+is\s+widely\s+(?:known|believed)"),
    ],
    "avoid-is": [
        alt(r"слугу\w+", r"виступає\s+(?:в\s+ролі|як)", r"може\s+похвалитися", r"є\s+не\s+чим\s+іншим,?\s+як",
            r"serves\s+as", r"stands\s+as", r"functions\s+as", r"boasts"),
    ],
    "chat-residue": [
        alt(r"сподіваюся,?\s+(?:це|що\s+це)\s+(?:допоможе|було\s+корисно)", r"чудове\s+(?:запитання|питання)",
            r"(?:ви|ти)\s+(?:абсолютно|цілком)\s+прав\w*", r"дайте\s+(?:мені\s+)?знати,?\s+якщо", r"дай\s+знати,?\s+якщо",
            r"якщо\s+(?:потрібно|треба|хочете|бажаєте),?\s+(?:я\s+)?(?:можу|допоможу)", r"хочете,?\s+(?:я|щоб\s+я)",
            r"хочеш,?\s+(?:я|щоб\s+я)", r"радий\s+допомогти", r"з\s+радістю\s+(?:допоможу|розповім)",
            r"i\s+hope\s+this\s+helps", r"great\s+question", r"you'?re\s+absolutely\s+right", r"let\s+me\s+know\s+if",
            r"would\s+you\s+like\s+me\s+to", r"want\s+me\s+to", r"happy\s+to\s+help"),
        re.compile(r"(?:^|[.!?]\s+)(?:Звісно|Звичайно|Certainly|Of\s+course|Sure)!", re.M),
        re.compile(r"^\s*(?:Ось|Here\s+is|Here'?s)\s+(?:ваш|ваша|ваше|ваші|твій|твоя|твоє|твої|your)" + E, re.M | re.I),
    ],
    "knowledge-limit": [
        alt(r"станом\s+на\s+(?:дату|момент)\s+(?:мого\s+)?(?:навчання|останнього\s+оновлення)",
            r"на\s+основі\s+доступної\s+(?:мені\s+)?інформації", r"наскільки\s+мені\s+відомо",
            r"(?:у|в)\s+відкритих\s+джерелах\s+(?:немає|не\s+знайдено|бракує)", r"інформаці\w+\s+(?:про\s+це\s+)?обмежен\w*",
            r"as\s+of\s+my\s+last", r"based\s+on\s+available\s+information", r"while\s+specific\s+details\s+are",
            r"not\s+(?:widely|publicly)\s+(?:available|documented|disclosed)", r"up\s+to\s+my\s+last\s+training"),
    ],
    "about-document": [
        alt(r"у\s+цьому\s+(?:документі|розділі|звіті)\s+(?:ми\s+)?(?:розглянемо|описано|наведено|розглядається)",
            r"нижче\s+(?:наведено|подано|описано)", r"(?:ця|наведена)\s+таблиця\s+(?:показує|демонструє)",
            r"цей\s+розділ\s+(?:описує|присвячено)", r"the\s+table\s+below\s+(?:shows|compares)",
            r"this\s+section\s+(?:describes|covers)", r"in\s+this\s+document,?\s+we"),
    ],
}

EMOJI = re.compile("[\U0001F300-\U0001FAFF☀-➿⭐⬆↔-⇿]")
HEADING = re.compile(r"^\s{0,3}#{1,6}\s+(.*)$")
BOLD_ITEM = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+\*\*[^*\n]{1,60}?\*\*\s*:?")
LIST_ITEM = re.compile(r"^\s*(?:[-*+]|\d+[.)])\s+")
STATUS = "✅✔❌⚠⛔✋ℹ🔴🟠🟡🟢🔵⚪"   # a status mark carries information — not decoration in a list item
DASH = re.compile(r"[—–]|\s--\s|\s-\s")
APOS = str.maketrans({"’": "'", "ʼ": "'", "`": "'"})


def result(**kw):
    print("AI_TELLS_RESULT " + json.dumps(kw, ensure_ascii=False, sort_keys=True))


def _blank(m):
    return " " * len(m.group(0))


# Spans never read (ai-tells.md §4): inline code, a quote, a square bracket (an evidence label), a link's target, a URL
PROTECT = (
    re.compile(r"<!--.*?-->"),
    re.compile(r"`[^`\n]*`"),
    re.compile(r"«[^«»\n]*»"),
    re.compile(r"\"[^\"\n]*\""),
    re.compile(r"“[^“”\n]*”"),
    re.compile(r"„[^„“\n]*“"),
    re.compile(r"\[[^\[\]\n]*\]"),
    re.compile(r"\]\([^)\n]*\)"),
    re.compile(r"(?:https?|ftp)://\S+"),
)


def masked_lines(text):
    """The draft's lines with every span the scan never reads blanked out, the line numbers kept. A line wholly out of
    scope (frontmatter, an HTML comment, a code fence and its body, a blockquote, an Altitude or Confidence line)
    becomes ""."""
    lines = (text or "").replace("\r\n", "\n").split("\n")
    out, fence, comment, front = [], False, False, bool(lines) and lines[0].strip() == "---"
    for i, raw in enumerate(lines):
        s = raw.strip()
        if front:
            out.append("")
            if i > 0 and s in ("---", "..."):
                front = False
            continue
        if comment:                                   # inside a multi-line HTML comment
            out.append("")
            comment = "-->" not in s
            continue
        if s.startswith("<!--") and "-->" not in s:
            out.append("")
            comment = True
            continue
        if s.startswith("```") or s.startswith("~~~"):
            fence = not fence
            out.append("")
            continue
        if fence or s.startswith(">") or re.match(r"^[*_]*(?:Altitude|Confidence)\s*:", s):
            out.append("")
            continue
        line = raw
        for p in PROTECT:
            line = p.sub(_blank, line)
        out.append(line.translate(APOS))
    return out


def paragraphs(lines):
    """[(first line index, [line indexes])] — blank lines part paragraphs, a heading is a paragraph of its own."""
    paras, cur = [], []
    for i, line in enumerate(lines):
        if not line.strip():
            if cur:
                paras.append(cur)
            cur = []
        elif HEADING.match(line):
            if cur:
                paras.append(cur)
            paras.append([i])
            cur = []
        else:
            cur.append(i)
    if cur:
        paras.append(cur)
    return paras


def _seed_pattern(avoid):
    words = []
    for w in avoid.translate(APOS).split():
        if w.endswith("*"):
            words.append(re.escape(w[:-1]) + r"\w*")
        else:
            words.append(re.escape(w))
    return re.compile(W + r"\s+".join(words) + E, re.I)


def load_seed(path):
    """[(avoid, use, compiled)] from a seed list — raises ValueError when it does not read."""
    with open(path, encoding="utf-8") as fh:
        recs = cc.read_yaml_records(fh.read(), "phrases")
    out = []
    for r in recs:
        avoid, use = str(r.get("avoid") or "").strip(), str(r.get("use") or "").strip()
        if not avoid or not use:
            raise ValueError("an entry without avoid or use")
        out.append((avoid, use, _seed_pattern(avoid)))
    return out


def _excerpt(line, start, end):
    a, b = max(0, start - 20), min(len(line), end + 20)
    return re.sub(r"\s+", " ", line[a:b]).strip()


def scan(text, seed):
    """{verdict, findings, counts, model_tells} for one draft (ai-tells.md §5)."""
    lines = masked_lines(text)
    raw = (text or "").replace("\r\n", "\n").split("\n")
    findings, spans = [], {}

    def add(tid, i, start, end, para, **extra):
        seen = spans.setdefault((tid, i), [])
        if any(start < b and a < end for a, b in seen):
            return                                  # two patterns of one tell on the same words: one finding
        seen.append((start, end))
        f = {"id": tid, "strength": STRENGTH[tid], "line": i + 1, "text": _excerpt(raw[i], start, end), "paragraph": para}
        f.update(extra)
        findings.append(f)

    paras = paragraphs(lines)
    for p, idxs in enumerate(paras):
        # phrase tells, line by line (a tell broken across lines is the model's to see)
        for i in idxs:
            line = lines[i]
            for tid, pats in PHRASES.items():
                for pat in pats:
                    for m in pat.finditer(line):
                        add(tid, i, m.start(), m.end(), p)
            for avoid, use, pat in seed:
                for m in pat.finditer(line):
                    add("officialese", i, m.start(), m.end(), p, use=use)
        # headings: an emoji or an arrow, or English Title Case of three words or more
        if len(idxs) == 1 and HEADING.match(lines[idxs[0]]):
            i = idxs[0]
            title = HEADING.match(lines[i]).group(1)
            caps = [w for w in re.findall(r"[A-Za-z][A-Za-z'-]+", title) if len(w) > 3]
            if EMOJI.search(title) or "→" in title or (len(caps) >= 3 and all(w[0].isupper() for w in caps)):
                add("decorative-headings", i, 0, len(raw[i]), p)
            continue
        for i in idxs:
            rest = lines[i][LIST_ITEM.match(lines[i]).end():] if LIST_ITEM.match(lines[i]) else ""
            if rest and EMOJI.match(rest) and rest[0] not in STATUS:
                add("decorative-headings", i, 0, len(raw[i]), p)
        # bold labels: three list items in a row that open with a bold label
        run = []
        for i in idxs + [None]:
            if i is not None and BOLD_ITEM.match(lines[i]):
                run.append(i)
                continue
            if len(run) >= 3:
                add("bold-labels", run[0], 0, len(raw[run[0]]), p, items=len(run))
            run = []
        # dashes as the connector: DASHES_WEAK or more in one paragraph of prose (a table row is not prose)
        prose = [i for i in idxs if not lines[i].lstrip().startswith("|")]
        n = sum(len(DASH.findall(lines[i][LIST_ITEM.match(lines[i]).end():] if LIST_ITEM.match(lines[i]) else lines[i]))
                for i in prose)
        if n >= DASHES_WEAK:
            add("dashes", prose[0], 0, min(len(raw[prose[0]]), 60), p, count=n)

    # the verdict
    act_paras = set()
    by_para = {}
    for f in findings:
        by_para.setdefault(f["paragraph"], []).append(f)
    for p, fs in by_para.items():
        weak_ids = {f["id"] for f in fs if f["strength"] == "weak"}
        words = sum(1 for f in fs if f["id"] == "ai-words")
        if any(f["strength"] == "strong" for f in fs) or len(weak_ids) >= 2 or words >= AI_WORDS_ACT:
            act_paras.add(p)
    for f in findings:
        f["act"] = f["strength"] == "strong" or f["paragraph"] in act_paras
    verdict = "act" if act_paras else ("weak" if findings else "clean")
    counts = {}
    for f in findings:
        counts[f["id"]] = counts.get(f["id"], 0) + 1
    model = [t[0] for t in TELLS if t[3] == "model"]
    return {"verdict": verdict, "findings": findings, "counts": counts, "model_tells": model,
            "paragraphs": len(paras)}


def cmd_scan(a):
    try:
        with open(a.text, encoding="utf-8") as fh:
            text = fh.read()
    except (OSError, UnicodeDecodeError) as e:
        result(command="scan", error="the text does not read: %s" % (getattr(e, "strerror", None) or type(e).__name__))
        return 2
    try:
        seed = load_seed(a.seed or SEED)
    except (OSError, ValueError) as e:
        result(command="scan", error="the seed list does not read: %s" % e)
        return 2
    r = scan(text, seed)
    result(command="scan", **r)
    return 0


def cmd_schema(_a):
    result(command="schema", tells=[{"id": t[0], "group": t[1], "strength": t[2], "found_by": t[3]} for t in TELLS],
           verdicts=list(VERDICTS), commands=list(COMMANDS))
    return 0


def check_protocol(root):
    """Errors for validate-consistency.sh check 38 — the protocol, the script, the seed list and the citing files agree."""
    errs, texts = [], {}
    cites = ("references/artifact-style-gate.md", "agents/artifact-checker.md",
             "skills/knowledge-library/references/glossary-workflows.md", "skills/knowledge-library/SKILL.md",
             "references/communication-frameworks.md")
    for rel in ("references/ai-tells.md",) + cites:
        try:
            with open(os.path.join(root, rel), encoding="utf-8") as fh:
                texts[rel] = fh.read()
        except OSError:
            errs.append("%s is missing" % rel)
    proto = texts.get("references/ai-tells.md")
    if proto is None:
        return errs
    for rel in cites:
        if rel in texts and "ai-tells.md" not in texts[rel]:
            errs.append("%s does not cite references/ai-tells.md" % rel)
    for rel in ("references/artifact-style-gate.md", "skills/knowledge-library/references/glossary-workflows.md"):
        if rel in texts and "ai_tells.py" not in texts[rel]:
            errs.append("%s does not name scripts/ai_tells.py" % rel)
    if "phrases-seed-uk.yaml" not in texts.get("skills/knowledge-library/references/glossary-workflows.md", "phrases-seed-uk.yaml"):
        errs.append("glossary-workflows.md GB-5 does not name phrases-seed-uk.yaml")
    try:
        seed = load_seed(os.path.join(root, "skills", "knowledge-library", "references", "phrases-seed-uk.yaml"))
        if len(seed) < 20:
            errs.append("phrases-seed-uk.yaml holds %d entries (at least 20)" % len(seed))
    except (OSError, ValueError) as e:
        errs.append("phrases-seed-uk.yaml does not read: %s" % e)
    sec = nt.section(proto, "3. The catalogue")
    rows = nt.table_after(sec, r"\| Id \| Tell \| Group \| Strength \| Found by \|")
    got = [(nt.tick(r[0]) or "?", (r[2] if len(r) > 2 else "").strip(), (r[3] if len(r) > 3 else "").strip(),
            (r[4] if len(r) > 4 else "").strip()) for r in rows]
    want = [(t[0], t[1], t[2], t[3]) for t in TELLS]
    if got != want:
        missing = [w[0] for w in want if w not in got]
        extra = [g[0] for g in got if g not in want]
        errs.append("ai-tells.md §3: the catalogue ≠ ai_tells.py TELLS (differs: %s)" % ", ".join(missing + extra or ["order"]))
    for tid in PHRASES:
        if tid not in STRENGTH:
            errs.append("ai_tells.py PHRASES has %s, which TELLS does not" % tid)
    for head, header, names, what in (
            ("5. The script", r"\| Verdict \| What \|", VERDICTS, "VERDICTS"),
            ("5. The script", r"\| Command \| What \|", COMMANDS, "COMMANDS")):
        sec = nt.section(proto, head)
        if what == "COMMANDS":
            rows = [nt.cmd_name(r[0]) for r in nt.table_after(sec, header)]
        else:
            rows = [nt.tick(r[0]) or "?" for r in nt.table_after(sec, header)]
        if rows != list(names):
            errs.append("ai-tells.md §%s: %s ≠ ai_tells.py %s %s" % (
                head.split(".")[0], "|".join(rows) or "(no table)", what, "|".join(names)))
    return errs


def main(argv=None):
    ap = argparse.ArgumentParser(prog="ai_tells.py", description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("scan")
    p.add_argument("--text", required=True)
    p.add_argument("--seed")
    sub.add_parser("schema")
    try:
        a = ap.parse_args(argv)
    except SystemExit as e:
        if e.code:
            result(command=None, error="wrong arguments")
            return 2
        return 0
    return {"scan": cmd_scan, "schema": cmd_schema}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
