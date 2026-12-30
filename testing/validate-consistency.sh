#!/usr/bin/env bash
# validate-consistency.sh — repo consistency checks (run locally or in CI).
# Usage: bash testing/validate-consistency.sh
set -uo pipefail
cd "$(dirname "$0")/.."

FAIL=0
err() { echo "FAIL: $*"; FAIL=1; }
ok()  { echo "ok:   $*"; }

# --- 1. Plugin version consistency -------------------------------------------
PLUGIN_VER=$(sed -n 's/.*"version": "\([0-9.]*\)".*/\1/p' .claude-plugin/plugin.json | head -1)
MARKET_VER=$(sed -n 's/.*"version": "\([0-9.]*\)".*/\1/p' .claude-plugin/marketplace.json | head -1)
README_VER=$(sed -n 's/^\*\*Version:\*\* \([0-9.]*\).*/\1/p' README.md | head -1)
CHANGELOG_VER=$(sed -n 's/^## v\([0-9.]*\) .*/\1/p' CHANGELOG.md | head -1)

[ -n "$PLUGIN_VER" ] || err "plugin.json: no structured \"version\" field"
if [ -n "$PLUGIN_VER" ]; then
  [ "$PLUGIN_VER" = "$MARKET_VER" ]    || err "version mismatch: plugin.json=$PLUGIN_VER marketplace.json=$MARKET_VER"
  [ "$PLUGIN_VER" = "$README_VER" ]    || err "version mismatch: plugin.json=$PLUGIN_VER README header=$README_VER"
  [ "$PLUGIN_VER" = "$CHANGELOG_VER" ] || err "version mismatch: plugin.json=$PLUGIN_VER CHANGELOG top entry=$CHANGELOG_VER"
  [ $FAIL -eq 0 ] && ok "plugin version consistent everywhere: $PLUGIN_VER"
fi

# README footer must match header
FOOTER_COUNT=$(grep -cF "**Version:** $README_VER" README.md || true)
[ "$FOOTER_COUNT" -ge 2 ] || err "README footer version differs from header ($README_VER found $FOOTER_COUNT time(s), expected 2)"

# The description Claude and Codex show on the plugin's card (since v3.20.0): one
# sentence, like other plugins' — no counts, no version, no release history (it
# had grown to 5 089 characters, a changelog nobody reads on a settings card).
# The version lives in the "version" fields alone; the counts in README (check 10).
if ! python3 - <<'PYEOF'; then err "plugin description: keep one sentence of at most 200 characters, the same in plugin.json, the marketplace entry and the Codex manifest (description and shortDescription), with no '**' and no version"
import json,re,sys
MAX=200
a=json.load(open(".claude-plugin/plugin.json"))["description"]
m=json.load(open(".claude-plugin/marketplace.json"))
entry=next((p.get("description","") for p in m.get("plugins",[]) if p.get("name")=="grow-product-manager"),"")
texts=[a,entry,m.get("description","")]
c={}
try:
    c=json.load(open(".codex-plugin/plugin.json")); texts += [c["description"], c.get("interface",{}).get("shortDescription","")]
    same = c["description"]==a and c.get("interface",{}).get("shortDescription")==a
except FileNotFoundError:
    same = True
def wrong(t):
    if len(t)>MAX: return "%d characters" % len(t)
    if "**" in t: return "markup **"
    if len(re.findall(r"[.!?](?:\s|$)",re.sub(r"\b(?:e\.g|i\.e|etc)\.","",t)))>1: return "more than one sentence"
    if re.search(r"\b\d+ (?:skills|agents|commands|connectors|hooks)\b",t): return "a component count (README holds them)"
    if re.search(r"(?<![/\w])v\d+(?:\.\d+)+\b|\b\d+\.\d+\.\d+\b|released \d{4}-\d{2}-\d{2}",t): return "a version or a release date"
    return None
bad=[(t, wrong(t)) for t in texts if wrong(t)]
for t, why in bad: print("  description (%s): %s…" % (why, t[:60]))
if a!=entry: print("  differs: the marketplace entry's description from plugin.json's")
if not same: print("  differs: .codex-plugin/plugin.json description or interface.shortDescription from plugin.json's")
long_=c.get("interface",{}).get("longDescription","")
if re.search(r"\b\d+ (?:skills|agents|commands|connectors|hooks)\b",long_):
    print("  .codex-plugin/plugin.json interface.longDescription: a component count (README holds them)"); bad.append(1)
sys.exit(0 if a and a==entry and same and not bad else 1)
PYEOF
else ok "plugin description: one sentence of $(python3 -c 'import json;print(len(json.load(open(".claude-plugin/plugin.json"))["description"]))') characters, the same in the three manifests"; fi

# Codex manifest (since v3.0.1): same version and description as plugin.json,
# plus the interface block that draws the card — logo files must exist.
if [ -f .codex-plugin/plugin.json ]; then
  CODEX_VER=$(python3 -c 'import json;print(json.load(open(".codex-plugin/plugin.json"))["version"])' 2>/dev/null)
  [ "$PLUGIN_VER" = "$CODEX_VER" ] || err "version mismatch: plugin.json=$PLUGIN_VER .codex-plugin/plugin.json=$CODEX_VER"
  python3 - <<'PYEOF' || err ".codex-plugin/plugin.json: description differs from .claude-plugin/plugin.json or interface assets missing"
import json,os,sys
a=json.load(open(".claude-plugin/plugin.json")); c=json.load(open(".codex-plugin/plugin.json"))
ok = a["description"]==c["description"] and c.get("skills")=="./skills/"
i=c.get("interface",{})
for k in ("logo","composerIcon"):
    ok = ok and os.path.isfile(i.get(k,""))
sys.exit(0 if ok else 1)
PYEOF
  ok "codex manifest: .codex-plugin/plugin.json in sync with plugin.json, logo assets present"
fi

# Claude listing icon (since v4.12.3): when plugin.json names an icon, it is a file inside the
# plugin, a PNG or JPEG, square, 512–2048 px on a side, under 2 MB (the documented listing rules).
if python3 -c 'import json,sys;sys.exit(0 if "icon" in json.load(open(".claude-plugin/plugin.json")) else 1)'; then
  if python3 - <<'PYEOF'; then ok "plugin icon: $(python3 -c 'import json;print(json.load(open(".claude-plugin/plugin.json"))["icon"])'), a square PNG/JPEG within the listing rules"; else err "plugin.json icon: must be a square PNG or JPEG inside the plugin, 512–2048 px, under 2 MB"; fi
import json,os,struct,sys
p=json.load(open(".claude-plugin/plugin.json"))["icon"]
f=os.path.normpath(p)
if os.path.isabs(f) or f.startswith("..") or not os.path.isfile(f): print("  missing or outside the plugin:",p); sys.exit(1)
if os.path.getsize(f)>=2*1024*1024: print("  2 MB or more:",p); sys.exit(1)
b=open(f,"rb").read()
if b[:8]==b"\x89PNG\r\n\x1a\n": w,h=struct.unpack(">II",b[16:24])
elif b[:2]==b"\xff\xd8":
    i=2; w=h=None
    while i+9<len(b):
        if b[i]!=0xFF: i+=1; continue
        m=b[i+1]
        if m in (0xC0,0xC1,0xC2,0xC3,0xC5,0xC6,0xC7,0xC9,0xCA,0xCB,0xCD,0xCE,0xCF):
            h,w=struct.unpack(">HH",b[i+5:i+9]); break
        i+=2+struct.unpack(">H",b[i+2:i+4])[0]
    if w is None: print("  no JPEG size found:",p); sys.exit(1)
else: print("  not a PNG or JPEG:",p); sys.exit(1)
if w!=h or not 512<=w<=2048: print("  %dx%d, expected square 512–2048:"%(w,h),p); sys.exit(1)
PYEOF
fi

# --- 2. SKILL.md frontmatter --------------------------------------------------
for f in skills/*/SKILL.md; do
  head -6 "$f" | grep -q '^name: '        || err "$f: missing 'name:' in frontmatter"
  head -6 "$f" | grep -Eq '^version: [0-9]+\.[0-9]+\.[0-9]+$' || err "$f: missing or malformed 'version:' in frontmatter"
  head -6 "$f" | grep -q '^description: ' || err "$f: missing 'description:' in frontmatter"
done
ok "SKILL.md frontmatter: $(ls -d skills/*/ | wc -l | tr -d ' ') skills checked"

# --- 3. No leftover editorial artifacts ---------------------------------------
# Match artifacts at line start only (historical CHANGELOG entries may mention the pattern in prose).
if grep -qn '^<!-- Препенди' CHANGELOG.md; then err "CHANGELOG.md contains leftover editorial prepend-instructions"; fi
# v2.0.1: the example file shipped an author-directed note ("Додай цю секцію у ...").
# Editorial artifacts are a repo-wide class, not a CHANGELOG-only one.
for f in local-context.example.md README.md; do
  if grep -qnE '^<!--[[:space:]]*(Додай|Препенди|TODO|FIXME|Встав)' "$f"; then
    err "$f contains a leftover editorial note addressed to the author"
  fi
done

# --- 4. Reference paths mentioned in skills must exist ------------------------
# Convention: in a SKILL.md, `references/X.md` may mean the root references/ dir
# OR the skill's own references/ subfolder. Accept either.
MISSING=0
for f in skills/*/SKILL.md; do
  skill_dir=$(dirname "$f")
  while IFS= read -r ref; do
    [ -f "$ref" ] || [ -f "$skill_dir/$ref" ] || { err "broken reference path in $f: $ref"; MISSING=1; }
  done < <(grep -hoE '\breferences/[a-z0-9-]+\.md' "$f" | sort -u)
done
[ $MISSING -eq 0 ] && ok "all reference paths in SKILL.md files resolve (root or skill-local)"

# --- 5. Old jira-data-protocol location must not reappear ---------------------
if grep -rqn 'skills/team-ops-reporter/references/jira-data-protocol' skills/ references/ README.md 2>/dev/null; then
  err "stale path to skills/team-ops-reporter/references/jira-data-protocol.md found (moved to references/ in v1.26.1)"
fi

# --- 6. CI gate parity --------------------------------------------------------
# validate.yml promises in a comment that its gate matches release.yml's "exactly".
# A comment cannot enforce that: if they drift, a PR goes green, merges, and the
# auto-release fails on main with no earlier signal. Check it instead of promising it.
gate_of() {  # extract the validator commands each workflow actually runs
  grep -hoE '(bash testing/validate-consistency\.sh|python3 testing/skill_lint\.py|python3 testing/seeded_leak_test\.py)' "$1" | sort -u
}
V_GATE=$(gate_of .github/workflows/validate.yml)
R_GATE=$(gate_of .github/workflows/release.yml)
if [ "$V_GATE" != "$R_GATE" ]; then
  err "CI gate drift: validate.yml and release.yml do not run the same validators
  validate.yml: $(echo "$V_GATE" | tr '\n' ' ')
  release.yml:  $(echo "$R_GATE" | tr '\n' ' ')"
else
  ok "CI gate parity: validate.yml == release.yml ($(echo "$V_GATE" | wc -l | tr -d ' ') validators)"
fi
# The strict-YAML env flag must be set in both, or one of them silently degrades.
V_YAML=$(grep -c 'GROW_LINT_REQUIRE_YAML' .github/workflows/validate.yml || true)
R_YAML=$(grep -c 'GROW_LINT_REQUIRE_YAML' .github/workflows/release.yml || true)
if [ "$V_YAML" -eq 0 ] || [ "$R_YAML" -eq 0 ]; then
  err "GROW_LINT_REQUIRE_YAML must be set in BOTH workflows (validate=$V_YAML, release=$R_YAML) — otherwise the strict frontmatter parse degrades to a warning that gates nothing"
fi

# --- 7. Plugin agents (agents/*.md) ------------------------------------------
# v2.5.0: the plugin ships named subagents. Their frontmatter is what the host
# parses — a typo there means the agent silently never loads, and the skill
# that chains to it falls back to inline mode without anyone noticing.
if [ -d agents ]; then
  for f in agents/*.md; do
    base=$(basename "$f" .md)
    head -12 "$f" | grep -q "^name: $base$"       || err "$f: frontmatter 'name:' must equal the file name ($base)"
    head -12 "$f" | grep -q '^description: '      || err "$f: missing 'description:' in frontmatter"
    head -12 "$f" | grep -Eq '^(tools|disallowedTools): ' || err "$f: an agent must declare 'tools:' or 'disallowedTools:' — an unrestricted agent is a general-purpose one and does not belong here"
    head -12 "$f" | grep -Eq '^model: (sonnet|opus|haiku|inherit)$' || err "$f: 'model:' must be one of sonnet|opus|haiku|inherit"
  done
  ok "agents frontmatter: $(ls agents/*.md | wc -l | tr -d ' ') agents checked"
fi

# --- 27. A restricted agent never falls back to an unrestricted one (v4.6.0) ----
# Every plugin agent declares `tools:` or `disallowedTools:` (check 7) — the restriction is the point: a debater
# without web, an extractor that only reads, a checker that cannot write. Up to v4.5.0 three protocols handed the same
# prompt to `general-purpose` when the named agent was missing, which runs with the host's whole tool set (an external
# scanner's finding). The fallback is the level a host without SUBAGENT already uses — inline or sequential in-session
# passes; a line in references/, skills/, agents/ or commands/ that names `general-purpose` in a file that names a
# restricted agent must say it is never used.
GP_ERRS=$(python3 - <<'PY_GP'
import glob, os, re
agents = []
for f in sorted(glob.glob("agents/*.md")):
    head = "".join(open(f, encoding="utf-8").readlines()[:12])
    if re.search(r"^(tools|disallowedTools):", head, re.M):
        agents.append(os.path.basename(f)[:-3])
files = [f for d in ("references", "skills", "agents", "commands") for f in glob.glob(os.path.join(d, "**", "*.md"), recursive=True)]
NEG = re.compile(r"\b(?:never|no|not|without)\s+(?:[\w-]+\s+){0,3}\W?general-purpose", re.I)   # «never a general-purpose …»
for f in sorted(files):
    text = open(f, encoding="utf-8").read()
    named = [a for a in agents if a in text]
    if not named:
        continue
    for n, line in enumerate(text.splitlines(), 1):
        if "general-purpose" in line and not NEG.search(line):
            print("%s:%d: names general-purpose as a stand-in where %s is named - a restricted agent falls back to an "
                  "in-session level, never to an unrestricted subagent" % (f, n, ", ".join(named)))
PY_GP
)
if [ -n "$GP_ERRS" ]; then
  while IFS= read -r line; do err "agent fallback: $line"; done <<EOF
$GP_ERRS
EOF
else
  ok "agent fallback: no protocol hands a restricted agent's prompt to general-purpose"
fi

# --- 8. Plugin commands (commands/*.md) --------------------------------------
# Every command is user-only by policy: they are service entry points, and the
# reason they exist is to stay OUT of the model's auto-routing (trigger-evals L).
if [ -d commands ]; then
  for f in commands/*.md; do
    head -8 "$f" | grep -q '^description: '                    || err "$f: missing 'description:' in frontmatter"
    head -8 "$f" | grep -q '^argument-hint: '                  || err "$f: missing 'argument-hint:' in frontmatter"
    head -8 "$f" | grep -q '^disable-model-invocation: true$'  || err "$f: commands are user-only — set 'disable-model-invocation: true'"
  done
  ok "commands frontmatter: $(ls commands/*.md | wc -l | tr -d ' ') commands checked"
fi

# --- 9. Declared connectors (.mcp.json) <-> integration-strategy table --------
# The host reads .mcp.json; the skills read the table in integration-strategy.md.
# If they drift, a skill looks for a namespace no connector provides (or a
# connector is declared that no skill knows how to call).
if [ -f .mcp.json ]; then
  MCP_KEYS=$(python3 -c 'import json,sys; d=json.load(open(".mcp.json")); print("\n".join(sorted(d.get("mcpServers", d).keys())))' 2>/dev/null) \
    || err ".mcp.json is not valid JSON"
  DOC_KEYS=$(sed -n '/^\*\*1a\. Declared connectors/,/^\*\*1b\./p' references/integration-strategy.md \
             | grep -v '^| `.mcp.json` key' | grep -oE '^\| `[^`]+`' | sed 's/^| `//; s/`$//' | sort)
  if [ "$MCP_KEYS" != "$DOC_KEYS" ]; then
    err "declared connectors drift: .mcp.json keys != integration-strategy.md 'Declared connectors' table
  .mcp.json: $(echo "$MCP_KEYS" | tr '\n' ' ')
  table:     $(echo "$DOC_KEYS" | tr '\n' ' ')"
  else
    ok "declared connectors: .mcp.json == integration-strategy.md ($(echo "$MCP_KEYS" | wc -l | tr -d ' ') servers)"
  fi
fi

# --- 11. Host hooks (hooks/hooks.json + scripts/) -----------------------------
# A hook that points at a missing or non-executable script fails silently at the
# host — the session simply never gets its digest. Check the wiring, not the prose.
N_HOOKS=0
if [ -f hooks/hooks.json ]; then
  HOOK_EVENTS=$(python3 -c '
import json,sys
d=json.load(open("hooks/hooks.json"))
ok={"SessionStart","SessionEnd","Stop","StopFailure","UserPromptSubmit","PreToolUse","PostToolUse","PostToolUseFailure","PermissionRequest","Notification","SubagentStart","SubagentStop","PreCompact","Setup"}
bad=[e for e in d.get("hooks",{}) if e not in ok]
if bad: print("BAD:"+",".join(bad)); sys.exit(0)
n=0
for e,groups in d["hooks"].items():
    for g in groups:
        for h in g.get("hooks",[]):
            n+=1
            if "timeout" not in h: print("NOTIMEOUT:"+e); sys.exit(0)
            if h.get("type")=="command":
                cmd=h["command"].replace("${CLAUDE_PLUGIN_ROOT}/","").replace("${PLUGIN_ROOT}/","").strip("\"")
                import os
                if not os.path.isfile(cmd): print("MISSING:"+cmd); sys.exit(0)
                if not os.access(cmd, os.X_OK): print("NOEXEC:"+cmd); sys.exit(0)
print(n)') || err "hooks/hooks.json is not valid JSON"
  case "$HOOK_EVENTS" in
    BAD:*)       err "hooks/hooks.json: unknown event(s) ${HOOK_EVENTS#BAD:}" ;;
    NOTIMEOUT:*) err "hooks/hooks.json: hook without 'timeout' under ${HOOK_EVENTS#NOTIMEOUT:} — a hung hook blocks the session" ;;
    MISSING:*)   err "hooks/hooks.json: command script not found: ${HOOK_EVENTS#MISSING:}" ;;
    NOEXEC:*)    err "hooks/hooks.json: command script not executable (chmod +x): ${HOOK_EVENTS#NOEXEC:}" ;;
    *)           N_HOOKS=$HOOK_EVENTS; ok "hooks: $N_HOOKS hook(s) wired to existing executable scripts" ;;
  esac
  for f in scripts/*.py; do python3 -m py_compile "$f" 2>/dev/null || err "$f does not compile"; done
fi

# --- 12. Description routing order (cross-host budget) -----------------------
# v3.0.0: Codex shares one ~15k-character budget across every listed skill, so a
# host with 80 skills shows ~190 characters per description. Routing must
# survive that cut: the guard against the nearest neighbour ("Not …") has to end
# inside the first 192 characters, and a parenthesised neighbour must be a real
# skill. Ukrainian keywords («…») must be present somewhere in the description.
# v3.10.1: Claude Code caps the whole skill listing (1% of the context window) and,
# over that cap, shows names only for the skills used least — 16 of 33 here, which
# explained 8 of 10 routing misses. Each description stays within 400 characters
# and all of them together within 10,000, so the plugin fits the room it had.
SKILL_NAMES=$(ls -d skills/*/ | xargs -n1 basename)
DESC_ISSUES=$(python3 - <<'PY_CHECK'
import re,glob,os
names={os.path.basename(os.path.dirname(f)) for f in glob.glob("skills/*/SKILL.md")}
total=0
for f in sorted(glob.glob("skills/*/SKILL.md")):
    m=re.search(r"^description: (.+)$", open(f,encoding="utf-8").read(), re.M)
    d=m.group(1) if m else ""
    total+=len(d)
    if len(d)>400:
        print(f"{f}: description is {len(d)} characters; keep it within 400 (crowded hosts show a skill without its description)")
    lead=d[:192]                       # characters, not bytes — the Codex cut is character-based
    if not re.search(r"\b(Not|Never|never)\b", lead):
        print(f"{f}: no routing guard ('Not …' / 'Never …') inside the first 192 characters of the description")
    if "«" not in d:
        print(f"{f}: description has no Ukrainian keywords («…»)")
    for n in set(re.findall(r"\(([a-z][a-z-]+)\)", lead)):
        if n not in names:
            print(f"{f}: guard names '({n})' inside the lead but no such skill exists")
if total>10000:
    print(f"skills/*/SKILL.md: descriptions total {total} characters; keep them within 10000 — move triggers to the skill's Routing section")
PY_CHECK
)
[ -z "$DESC_ISSUES" ] || { echo "$DESC_ISSUES" | while IFS= read -r line; do err "$line"; done; FAIL=1; }
ok "description routing order: $(ls skills/*/SKILL.md | wc -l | tr -d ' ') leads carry a guard within 192 chars + Ukrainian keywords; each ≤ 400 chars, all ≤ 10000"

# --- 13. Commands stay typed-only on every host -----------------------------
# Claude honours disable-model-invocation (check 8); Codex migrates commands
# into routable skills and skips any whose body has $1 / $ARGUMENTS. So a
# command must (a) describe its argument in prose and (b) open its description
# with the typed-only guard naming itself — trigger-evals Group L, measured.
if [ -d commands ]; then
  for f in commands/*.md; do
    base=$(basename "$f" .md)
    grep -Eq '\$1\b|\$ARGUMENTS' "$f" && err "$f: contains \$1 / \$ARGUMENTS — Codex skips such commands; describe the argument in prose"
    head -8 "$f" | grep -q "^description: Typed command /grow-product-manager:$base only" \
      || err "$f: description must open with 'Typed command /grow-product-manager:$base only' (conversational phrases route to skills, trigger-evals L)"
  done
  ok "commands typed-only: $(ls commands/*.md | wc -l | tr -d ' ') commands guarded, no argument placeholders"
fi

# --- 14. Host packaging: path rule, Codex agent ports, host matrix -----------
# A bare references/<file>.md resolves against the skill's own folder on Codex,
# so every skill and every command that names a reference opens with the Path
# rule. agents/*.md are the source of truth for .codex/agents/*.toml — a
# missing or renamed port silently leaves Codex without that role, and (since
# v3.8.0) a port whose body drifted leaves Codex on an old checklist: the
# toml developer_instructions must equal the agent body apart from the opening
# "Host note:" paragraph, and the description must match. The host matrix must
# list every skill exactly once.
PREV_FAIL_14=$FAIL; FAIL=0   # check 14 reports ok only when it raised nothing itself
for f in skills/*/SKILL.md; do
  grep -q '^> \*\*Path rule\.\*\*' "$f" || err "$f: missing the Path rule paragraph (references/ resolution on hosts that hand the skill only its own folder)"
done
for f in commands/*.md; do
  if grep -q 'references/' "$f"; then
    grep -q '^> \*\*Path rule\.\*\*' "$f" || err "$f: names a references/ file but has no Path rule paragraph"
  fi
done
if [ -d agents ]; then
  for f in agents/*.md; do
    base=$(basename "$f" .md)
    [ -f ".codex/agents/$base.toml" ] || err "agents/$base.md has no Codex port at .codex/agents/$base.toml"
    [ -f ".codex/agents/$base.toml" ] && grep -q "^name = \"$base\"" ".codex/agents/$base.toml" \
      || err ".codex/agents/$base.toml: name must equal \"$base\""
  done
  # Body parity (.codex/agents/README.md: "never let the two drift"). stderr is
  # captured too, so a crash in the comparison reads as a failure, not as green.
  PORT_ISSUES=$(python3 - 2>&1 <<'PY_PORT'
import glob, json, os, re
try:
    import tomllib                  # Python >= 3.11 (CI): also proves the port is valid TOML
except ImportError:
    tomllib = None
def port_fields(raw):
    if tomllib:
        t = tomllib.loads(raw)
        return t.get("description"), t.get("developer_instructions")
    # Older Python: the generated shape — a one-line basic-string description
    # and a triple-quoted literal block, whose first newline TOML trims.
    d = re.search(r'^description = (".*")$', raw, re.M)
    i = re.search(r"^developer_instructions = '''\n?(.*?)'''", raw, re.S | re.M)
    return (json.loads(d.group(1)) if d else None), (i.group(1) if i else None)
for f in sorted(glob.glob("agents/*.md")):
    port = ".codex/agents/" + os.path.basename(f)[:-3] + ".toml"
    if not os.path.isfile(port):
        continue                    # already reported above
    m = re.match(r"---\n(.*?)\n---\n(.*)\Z", open(f, encoding="utf-8").read(), re.S)
    if not m:
        print(f"{f}: no frontmatter block, cannot compare it with {port}"); continue
    fm, body = m.group(1), m.group(2)
    try:
        desc, di = port_fields(open(port, encoding="utf-8").read())
    except Exception as e:
        print(f"{port}: not valid TOML ({e})"); continue
    md_desc = re.search(r"^description: (.*)$", fm, re.M)
    if desc != (md_desc.group(1) if md_desc else None):
        print(f"{port}: description differs from {f}; regenerate the port")
    if di is None:
        print(f"{port}: no developer_instructions"); continue
    head, _, rest = di.lstrip("\n").partition("\n\n")
    if not head.startswith("Host note:"):
        print(f"{port}: developer_instructions must open with the 'Host note:' paragraph"); continue
    a, b = body.strip().split("\n"), rest.strip().split("\n")
    if a != b:
        n = next((k for k in range(min(len(a), len(b))) if a[k] != b[k]), min(len(a), len(b)))
        line = fm.count("\n") + 4 + (len(body) - len(body.lstrip("\n"))) + n
        print(f"{port}: developer_instructions differ from the body of {f} beyond the host note "
              f"(first difference at {f}:{line}); regenerate the port")
PY_PORT
)
  [ -z "$PORT_ISSUES" ] || { echo "$PORT_ISSUES" | while IFS= read -r line; do err "$line"; done; FAIL=1; }
fi
if [ -f testing/host-matrix.md ]; then
  for n in $SKILL_NAMES; do
    [ "$(grep -c "^| \`$n\` |" testing/host-matrix.md)" = "1" ] || err "testing/host-matrix.md: skill '$n' must appear exactly once"
  done
  N_ROWS=$(grep -cE '^\| `[a-z-]+` \|' testing/host-matrix.md)
  [ "$N_ROWS" = "$(echo "$SKILL_NAMES" | wc -l | tr -d ' ')" ] || err "testing/host-matrix.md: $N_ROWS skill rows, expected one per skill"
  # v3.21.0: the matrix's summary line and README's "Per-skill result" row are counted from the rows —
  # README said 31 · 15/16 · 21/10 · 22/9 for two releases after the matrix moved on.
  MATRIX_ISSUES=$(python3 - <<'PY_MATRIX'
import re
m = open("testing/host-matrix.md", encoding="utf-8").read()
head = re.search(r"^\| Skill \|(.*)\| Degraded mode / reason \|$", m, re.M)
if not head:
    raise SystemExit("testing/host-matrix.md: no header row «| Skill | <hosts> | Degraded mode / reason |»")
hosts = [h.strip() for h in head.group(1).split("|")]
rows = [[c.strip() for c in r.split("|")[:len(hosts)]] for r in re.findall(r"^\| `[a-z-]+` \|(.*)$", m, re.M)]
odd = sorted({c for r in rows for c in r if c not in ("full", "degraded", "n/a")})
if odd:
    print("testing/host-matrix.md: a cell is none of full / degraded / n/a: " + ", ".join(repr(c) for c in odd))
counts = [{k: sum(1 for r in rows if r[i] == k) for k in ("full", "degraded", "n/a")} for i in range(len(hosts))]
line = " · ".join("**%s** %d full / %d degraded / %d n/a" % (h, c["full"], c["degraded"], c["n/a"]) for h, c in zip(hosts, counts))
if line not in m:
    print("testing/host-matrix.md: the summary line does not match the rows — expected: " + line)
cell = lambda c: " / ".join("%d %s" % (c[k], k) for k in ("full", "degraded", "n/a") if c[k]) or "—"
want = "| Per-skill result | " + " | ".join(cell(c) for c in counts) + " |"
readme = open("README.md", encoding="utf-8").read()
if want not in readme:
    got = next((l for l in readme.splitlines() if l.startswith("| Per-skill result |")), "(no such row)")
    print("README.md: 'Per-skill result' row differs from testing/host-matrix.md — expected: %s · found: %s" % (want, got))
PY_MATRIX
) || MATRIX_ISSUES="${MATRIX_ISSUES:+$MATRIX_ISSUES
}the host-matrix check itself failed (python3 exit $?) — run it by hand: see validate-consistency.sh check 14"
  [ -z "$MATRIX_ISSUES" ] || { echo "$MATRIX_ISSUES" | while IFS= read -r line; do err "$line"; done; FAIL=1; }
else
  err "testing/host-matrix.md is missing (skill × host × full/degraded/n-a)"
fi
[ "$FAIL" = 0 ] && ok "host packaging: path rule in every skill, $(ls agents/*.md 2>/dev/null | wc -l | tr -d ' ') Codex agent ports (bodies in sync), host matrix covers every skill"
[ "$PREV_FAIL_14" = 1 ] && FAIL=1

# --- 15. Thin core: every SKILL.md <= 400 lines ----------------------------
# v3.4.0: the thin-core rule ("skill cores <= 400 lines; long procedures live in
# skill-local references/") was prose until seven cores had drifted to 405-617
# lines. A limit nobody measures is a limit nobody keeps, so measure it.
THIN_MAX=400
THIN_BAD=0
for f in skills/*/SKILL.md; do
  n=$(wc -l < "$f" | tr -d ' ')
  if [ "$n" -gt "$THIN_MAX" ]; then
    err "$f: $n lines — thin core is <= $THIN_MAX; move long procedures to skills/<skill>/references/"; THIN_BAD=1
  fi
done
[ "$THIN_BAD" -eq 0 ] && ok "thin core: every SKILL.md <= $THIN_MAX lines (longest: $(wc -l skills/*/SKILL.md | grep -v ' total$' | sort -n | tail -1 | awk '{print $1" "$2}'))"

# --- 16. Context manifest covers every skill (v3.12.0) -----------------------
# `ctx read --skill <name>` gives a skill only what references/context-manifest.yaml names; a
# skill without an entry, a setting name nothing matches, or a required field of "Which Skills
# Read What" the manifest drops would silently starve Step 0c.
MANIFEST_ERRS=$(python3 -c "import sys; sys.path.insert(0, 'scripts'); import ctx_read; print('\n'.join(ctx_read.check_manifest('.')))" 2>&1)
if [ -n "$MANIFEST_ERRS" ]; then
  while IFS= read -r line; do err "context manifest: $line"; done <<EOF
$MANIFEST_ERRS
EOF
else
  ok "context manifest covers $(ls -d skills/*/ | wc -l | tr -d ' ') skills"
fi

# --- 17. The MCP client's allow-list stays inside the contract (v3.13.0) ------
# scripts/ctx_mcp.py calls only the tools of ALLOWED, and the engine reads a repository, it never writes to one. The
# tool table of context-provider-protocol.md section 2 is what a provider's server promises (contract vault/v1): a name
# added to ALLOWED that the table does not list, a write tool say, would send the engine to a tool nobody promised.
ALLOW_ERRS=$(python3 - 2>&1 <<'PY_ALLOW'
import re, sys
sys.path.insert(0, "scripts")
import ctx_mcp
doc = open("references/context-provider-protocol.md", encoding="utf-8").read()
sec = re.search(r"^## 2\. Contract.*?(?=^## )", doc, re.S | re.M)
table = set(re.findall(r"^\| `([a-z_]+)`", sec.group(0), re.M)) if sec else set()
if not table:
    print("references/context-provider-protocol.md: no tool table found in section 2 (Contract vault/v1)")
for name in sorted(ctx_mcp.ALLOWED - table):
    print("scripts/ctx_mcp.py: ALLOWED lists '%s', which is not a tool of the vault/v1 table in references/context-provider-protocol.md section 2" % name)
PY_ALLOW
)
if [ -n "$ALLOW_ERRS" ]; then
  echo "$ALLOW_ERRS" | while IFS= read -r line; do err "MCP allow-list: $line"; done; FAIL=1
else
  ok "MCP allow-list: every tool ctx_mcp.ALLOWED may call is in the vault/v1 table of context-provider-protocol.md section 2"
fi

# --- 18. Fixture contexts carry well-formed managed regions (v3.13.0) ---------
# `ctx provider plan/apply` find a repository's blocks in the user's records with ctx_blocks.find_regions, which leaves
# a block out of the plan when its markers are broken, nested or repeated. A fixture that carried such a block would
# teach the tests the wrong thing without a sound; broken and repeated regions are built inside the tests, so every
# markdown fixture of the context tests (testing/fixtures/ctx*/) must read clean for each namespace it holds.
FIXTURE_OUT=$(python3 - 2>&1 <<'PY_FIXTURES'
import glob, re, sys
sys.path.insert(0, "scripts")
import ctx_blocks
files = sorted(glob.glob("testing/fixtures/ctx*/**/*.md", recursive=True))
if not files:
    print("testing/fixtures/ctx*/: no markdown fixture found")
regions = 0
for f in files:
    text = open(f, encoding="utf-8").read()
    # the namespaces whose begin marker the file holds ("<ns>:section:begin" is a wrapper, not a region)
    for ns in sorted(set(re.findall(r"<!--\s*([A-Za-z0-9_.-]+):begin(?![A-Za-z0-9_:.])", text))):
        found, errors = ctx_blocks.find_regions([{"id": f, "body": text}], ns)
        regions += len(found)
        for x in errors:
            print("%s: namespace %s, block %s: %s" % (f, ns, x["block"] or "?", x["why"]))
print("SUMMARY %d %d" % (len(files), regions))
PY_FIXTURES
)
FIXTURE_ERRS=$(echo "$FIXTURE_OUT" | grep -v '^SUMMARY ' || true)
if [ -n "$FIXTURE_ERRS" ]; then
  echo "$FIXTURE_ERRS" | while IFS= read -r line; do err "fixture regions: $line"; done; FAIL=1
else
  FIXTURE_SUM=$(echo "$FIXTURE_OUT" | sed -n 's/^SUMMARY \([0-9]*\) \([0-9]*\)$/\1 fixtures, \2 regions/p')
  ok "fixture regions: ${FIXTURE_SUM:-no fixtures} read clean by ctx_blocks.find_regions"
fi

# --- 19. search_types of the manifest = SKILL_CONTEXT_MAP (v3.16.0) ---------
# `ctx search --skill <name>` weighs the artifact types of `search_types` in references/context-manifest.yaml; the
# SKILL_CONTEXT_MAP table of references/vault-protocol.md stays for people and for hosts without a shell. A type added
# to one and not the other would make the two kinds of host search for different things: every skill's search_types
# must be the main types of its row (none for a "(none ...)" row), in the same order.
TYPES_ERRS=$(python3 -c "import sys; sys.path.insert(0, 'scripts'); import ctx_read; print('\n'.join(ctx_read.check_search_types('.')))" 2>&1)
if [ -n "$TYPES_ERRS" ]; then
  while IFS= read -r line; do err "search_types: $line"; done <<EOF
$TYPES_ERRS
EOF
else
  ok "search_types: every skill's types in context-manifest.yaml match its SKILL_CONTEXT_MAP row"
fi

# --- 20. The example provider kit stays sound (v3.23.0) ---------------------
# examples/provider-kit/zorg-core is what a team copies to share its context; it must
# pass the plugin's own kit check (ctx_kit.check), or the example teaches a broken kit.
KIT_ERRS=$(python3 -c "import sys; sys.path.insert(0, 'scripts'); import ctx_kit; m, model, p = ctx_kit.check('examples/provider-kit/zorg-core'); print('\n'.join(p))" 2>&1)
if [ -n "$KIT_ERRS" ]; then
  while IFS= read -r line; do err "provider kit example: $line"; done <<EOF
$KIT_ERRS
EOF
else
  ok "provider kit example: examples/provider-kit/zorg-core passes ctx_kit.check"
fi

# --- 21. The registry of region namespaces = ctx_regions.NAMESPACES (v4.0.0) ---
# `ctx audit` and the write gate read a note's generated regions by scripts/ctx_regions.py; the Registry table of
# references/vault-schema.md is what a person reads. A namespace added to one and not the other would have the audit
# call a sound region unknown, or let an unknown one pass.
REG_ERRS=$(python3 -c "import sys; sys.path.insert(0, 'scripts'); import ctx_regions; print('\n'.join(ctx_regions.check_registry('.')))" 2>&1)
if [ -n "$REG_ERRS" ]; then
  while IFS= read -r line; do err "region registry: $line"; done <<EOF
$REG_ERRS
EOF
else
  ok "region registry: vault-schema.md's table = ctx_regions.NAMESPACES"
fi

# --- 22. The registry copy carries this release -------------------------------
# A registry that syncs .ai-registry/skills/<name>/ never reads the root, so that folder is a copy that
# testing/registry_copy.py rebuilds at release. Between releases it lags main on purpose — only its
# manifests are read here: a release that bumps plugin.json and skips the rebuild would hand the registry
# the previous release under the new version. Its full content is checked with --check after the release commit.
# Since v4.1.1 the marketplace entry installs from the copy: with "./" a host that imports the whole repository
# found the copy's manifest inside the plugin's tree and refused every release after 4.0.1.
if [ -f testing/registry_copy.py ]; then
  COPY_ERRS=$(python3 testing/registry_copy.py --manifests 2>&1)
  if [ -n "$COPY_ERRS" ]; then
    while IFS= read -r line; do
      case "$line" in
        marketplace.json*) err "registry copy: $line" ;;
        *) err "registry copy: $line — rebuild it: python3 testing/registry_copy.py" ;;
      esac
    done <<EOF
$COPY_ERRS
EOF
  else
    ok "registry copy: its three manifests carry plugin.json's name and version $PLUGIN_VER; the marketplace installs from it"
  fi
fi

# --- 23. The tools seed stays sound (v4.2.0) -----------------------------------
# references/tools-seed.yaml is the first records of every user's tools registry (references/tool-registry.md):
# a record naming a skill that does not exist would be suggested at a step no skill has, and a connector the
# plugin declares without a record would never be suggested at all. Since v4.3.0 `publishes` is a list of the
# kinds a result can be published as: the seed writes the list form a user's registry keeps, and an unknown kind
# would offer a place for a result no skill makes.
SEED_ERRS=$(python3 -c "import sys; sys.path.insert(0, 'scripts'); import tools_scan; print('\n'.join(tools_scan.check_seed('.')))" 2>&1)
if [ -n "$SEED_ERRS" ]; then
  while IFS= read -r line; do err "tools seed: $line"; done <<EOF
$SEED_ERRS
EOF
else
  ok "tools seed: every record sound, every declared connector has one"
fi

# --- 24. The publication record is one schema (v4.3.0) ------------------------
# A note's `published` field is written by scripts/publications.py, described for people in vault-schema.md and used
# by the skills through artifact-publishing.md; its kinds are the tools registry's `publishes`. A kind, a surface or an
# audience added to one of them alone would make a skill record a place another one cannot read back.
PUB_ERRS=$(python3 -c "import sys; sys.path.insert(0, 'scripts'); import publications; print('\n'.join(publications.check_schema('.')))" 2>&1)
if [ -n "$PUB_ERRS" ]; then
  while IFS= read -r line; do err "published field: $line"; done <<EOF
$PUB_ERRS
EOF
else
  ok "published field: vault-schema.md, artifact-publishing.md, publications.py and the registry's publishes agree"
fi

# --- 25. The inferred manifest is what the protocol says (v4.4.0) -------------------
# A core with no manifest is connected through one scripts/ctx_infer.py infers (context-provider-protocol.md §9). The
# protocol tells a core's owner and a reviewer what search leaves out of such a core and what is never inferred. Checked
# both ways: the built-in list and the code's INFERRED_EXCLUDE; every PERSONAL_EXCLUDE expression named in «Search in
# the core» and every expression that paragraph promises present in the code; and infer() run on the example kit
# without its manifest emits no key the protocol says is never inferred.
INF_ERRS=$(python3 -c "import sys; sys.path.insert(0, 'scripts'); import ctx_infer; print('\n'.join(ctx_infer.check_protocol('.')))" 2>&1)
if [ -n "$INF_ERRS" ]; then
  while IFS= read -r line; do err "inferred manifest: $line"; done <<EOF
$INF_ERRS
EOF
else
  ok "inferred manifest: context-provider-protocol.md §9 and ctx_infer.py agree (exclusions, never-inferred keys)"
fi

# --- 26. The story map is one schema (v4.6.0) --------------------------------------
# roadmap-architect's `story-map` mode follows references/story-map-protocol.md, and scripts/story_map.py parses the
# note it describes. A frontmatter field, a column, a script finding or a command added to one of them alone would
# have the skill write a note the script misreads; a status canon that drifts from planning-core.md §3 would count a
# slice's progress against words initiative-status never gives. Also: the skill cites the protocol, vault-schema's
# roadmap row names the story map, and artifact-publishing.md §5 has the map's key row.
MAP_ERRS=$(python3 -c "import sys; sys.path.insert(0, 'scripts'); import story_map; print('\n'.join(story_map.check_protocol('.')))" 2>&1)
if [ -n "$MAP_ERRS" ]; then
  while IFS= read -r line; do err "story map: $line"; done <<EOF
$MAP_ERRS
EOF
else
  ok "story map: story-map-protocol.md, story_map.py, planning-core.md §3, vault-schema, artifact-publishing §5 and roadmap-architect agree"
fi

# --- 28. The journey map is one schema (v4.7.0) ------------------------------------
# cjm-research's `journey` mode follows references/journey-protocol.md, and scripts/journey_map.py parses the note it
# describes. A frontmatter field, a column, a lane, a metric level, a script finding or a command added to one of them
# alone would have the skill write a note the script misreads, or a check the protocol never names. Also: the skill
# cites the protocol and has its Step J, vault-schema has the cjm-journey type and the health-check snapshot fields the
# map reads (date, period, health_score, stages), vault-protocol saves the note by name, the scheduled health-check runs
# the refresh, artifact-publishing.md §5 has the journey dashboard's key, and the protocol's lane classes, parents and
# thresholds (§2, §5, §6) are the script's (since review 2).
JOURNEY_ERRS=$(python3 -c "import sys; sys.path.insert(0, 'scripts'); import journey_map; print('\n'.join(journey_map.check_protocol('.')))" 2>&1)
if [ -n "$JOURNEY_ERRS" ]; then
  while IFS= read -r line; do err "journey map: $line"; done <<EOF
$JOURNEY_ERRS
EOF
else
  ok "journey map: journey-protocol.md, journey_map.py, vault-schema and vault-protocol (cjm-journey, snapshot fields), artifact-publishing §5, cjm-reports and cjm-research agree"
fi

# --- 29. The journey map's board is one schema (v4.8.0) ---------------------------
# The board's roles, diff categories and board-take rules (refused / named) in journey-protocol.md §12 are
# journey_map.py's, §11 builds the board from board-layout, and §12 names the team's source. artifact-publishing.md §1
# names cjm-research as a `board` consumer and §2 lists the host's typed board; the seed's miro record serves
# cjm-research; story_map.py and journey_map.py both read boards through scripts/board_state.py and define no reader of
# their own. A role or a rule added to one side alone would have the skill take into the note what the script refuses,
# or a board reader drift between the two maps.
BOARD_ERRS=$(python3 -c "import sys; sys.path.insert(0, 'scripts'); import journey_map; print('\n'.join(journey_map.check_board_protocol('.')))" 2>&1)
if [ -n "$BOARD_ERRS" ]; then
  while IFS= read -r line; do err "journey board: $line"; done <<EOF
$BOARD_ERRS
EOF
else
  ok "journey board: journey-protocol.md §11–§12, journey_map.py, artifact-publishing §1–§2, the miro seed record and board_state.py agree"
fi

# --- 30. The journey portfolio is one schema (v4.9.0) ----------------------------
# journey-protocol.md §13 is scripts/journey_portfolio.py's: its commands, the map's columns, the attention reasons and
# the drop threshold (the health-check's own escalation), the hand CJM's fields, findings and mark, the skips, and how
# the notes are found (`ctx search --type`). artifact-publishing.md §5 holds the portfolio's key, native-surfaces.md §2
# its row, cjm-reports.md re-renders its page on schedule, context-protocol.md documents `search --type`, and the
# script imports journey_map.py rather than copying it. A reason or a field on one side alone would have the skill
# show the user a portfolio the script does not compute, or read of a hand CJM what the protocol never allowed.
PORTFOLIO_ERRS=$(python3 -c "import sys; sys.path.insert(0, 'scripts'); import journey_portfolio; print('\n'.join(journey_portfolio.check_protocol('.')))" 2>&1)
if [ -n "$PORTFOLIO_ERRS" ]; then
  while IFS= read -r line; do err "journey portfolio: $line"; done <<EOF
$PORTFOLIO_ERRS
EOF
else
  ok "journey portfolio: journey-protocol.md §13, journey_portfolio.py, artifact-publishing §5, native-surfaces §2, cjm-reports, context-protocol and the import of journey_map agree"
fi

# --- 31. Trusted endpoints: one way to a client (v4.9.1) ------------------------
# The audit of 2026-11-20: a provider registration decided where the engine sent its header and the user's queries.
# Since v4.9.1 scripts/ctx_endpoints.py's client_for is the one way to an MCP client — no other script names the client
# class or reads a header with headers_from_env —, the trust file lives under ~/.grow-pm and outside the registrations'
# folder and every vault, and context-provider-protocol.md §13 names the code's reasons, commands, loopback hosts and lines
# (and the parser has the commands). A second way to a client, or a protocol that promises another word than the engine
# prints, would bring the finding back without a sound.
TRUST_ERRS=$(python3 -c "import sys; sys.path.insert(0, 'scripts'); import ctx_endpoints; print('\n'.join(ctx_endpoints.check_protocol('.')))" 2>&1)
if [ -n "$TRUST_ERRS" ]; then
  while IFS= read -r line; do err "trusted endpoints: $line"; done <<EOF
$TRUST_ERRS
EOF
else
  ok "trusted endpoints: client_for is the one way to a client, the trust file outside every vault, §13 of context-provider-protocol.md is ctx_endpoints.py's"
fi

# --- 32. A core's paths stay inside the core (v4.11.1) ---------------------------
# The audit of 2026-11-25: a core's manifest (dashboard_file, personal_notes) and role model named paths the bundle
# builder wrote to outside --out. Since v4.11.1 every path key is confined (PATH_KEYS, role_model_problem), every write
# goes through wr/copy_one/guard and main() sets WRITE_ROOTS; context-provider-protocol.md §3a says so. A new path key
# read without confinement, or a write that skips the guard, would bring the finding back without a sound.
PATHS_ERRS=$(python3 -c "import sys; sys.path.insert(0, 'scripts'); import provider_bundle; print('\n'.join(provider_bundle.check_protocol('.')))" 2>&1)
if [ -n "$PATHS_ERRS" ]; then
  while IFS= read -r line; do err "core paths: $line"; done <<EOF
$PATHS_ERRS
EOF
else
  ok "core paths: every path a core names stays inside it, every write of the bundle builder inside --out (§3a of context-provider-protocol.md)"
fi

# --- 33. The epic chain is one schema (v4.19.0) ----------------------------------
# roadmap-architect `onboard` writes an epic by references/epic-chain-protocol.md, and scripts/epic_chain.py plans it.
# A state, an operation, a finding, a field of the note's record or a command added to one of them alone would have the
# skill act on a plan the protocol never names, or record a field the planner never reads back — and a second run would
# create a second Epic. Also: planning-core.md, roadmap-architect, write-concept and task-creator cite the protocol.
EPIC_ERRS=$(python3 -c "import sys; sys.path.insert(0, 'scripts'); import epic_chain; print('\n'.join(epic_chain.check_protocol('.')))" 2>&1)
if [ -n "$EPIC_ERRS" ]; then
  while IFS= read -r line; do err "epic chain: $line"; done <<EOF
$EPIC_ERRS
EOF
else
  ok "epic chain: epic-chain-protocol.md, epic_chain.py, planning-core.md and the three skills agree"
fi

# --- 34. The change sync is one schema (v4.20.0) ---------------------------------
# A kind of change, a state, an operation, a finding, a field of the note's record or a command added to one of them
# alone would have the skill act on a plan the protocol never names, or leave a write undone that the next run never
# reads back. Also: requirements-creator, task-creator and meeting-processor cite the protocol.
SYNC_ERRS=$(python3 -c "import sys; sys.path.insert(0, 'scripts'); import change_sync; print('\n'.join(change_sync.check_protocol('.')))" 2>&1)
if [ -n "$SYNC_ERRS" ]; then
  while IFS= read -r line; do err "change sync: $line"; done <<EOF
$SYNC_ERRS
EOF
else
  ok "change sync: change-sync-protocol.md, change_sync.py and the three skills agree"
fi

# --- 35. The routing map stays a map (v4.21.0) -----------------------------------
# A host that lists skills by name only routes on the name; the SessionStart digest's routing line, built from
# references/routing-map.md, carries the words for a skill whose name does not say them. Every entry names a real
# skill once, the entries stay within ROUTING_MAX characters (session_start.py prints no line over it, never a cut
# one), and the map holds no URL — the digest is header only.
ROUTE_ERRS=$(python3 -c "import sys; sys.path.insert(0, 'scripts'); import session_start as s; print('\n'.join(s.check_routing_map('.')))" 2>&1)
if [ -n "$ROUTE_ERRS" ]; then
  while IFS= read -r line; do err "$line"; done <<EOF
$ROUTE_ERRS
EOF
else
  ok "routing map: $(python3 -c "import sys; sys.path.insert(0, 'scripts'); import session_start as s; e = s.routing_entries('.'); print('%d entries, %d of %d characters' % (len(e), len(' | '.join('%s — %s' % x for x in e)), s.ROUTING_MAX))")"
fi

# --- 36. The design snapshot is one schema (v4.25.0) -------------------------------
# A source, a kind of design change, a result, a finding or a command added to design_snapshot.py or to
# change-sync-protocol.md §12 alone would have Sync act on a change the protocol never names. Also:
# requirements-creator and design-bridge name the script they run.
DESIGN_ERRS=$(python3 -c "import sys; sys.path.insert(0, 'scripts'); import design_snapshot; print('\n'.join(design_snapshot.check_protocol('.')))" 2>&1)
if [ -n "$DESIGN_ERRS" ]; then
  while IFS= read -r line; do err "design snapshot: $line"; done <<EOF
$DESIGN_ERRS
EOF
else
  ok "design snapshot: change-sync-protocol.md §12, design_snapshot.py and the two skills agree"
fi

# --- 37. The check for tasks already there is one schema (v4.28.0) ---------------
# A verdict, a result, a finding or a command added to task_dupes.py or to task-dupes-protocol.md alone would have
# task-creator create on a verdict the protocol never names — a second task for one already in Jira. Also:
# task-creator names the script, and change-sync-protocol.md, meeting-processor's chaining and focus-advisor cite
# the protocol.
DUPES_ERRS=$(python3 -c "import sys; sys.path.insert(0, 'scripts'); import task_dupes; print('\n'.join(task_dupes.check_protocol('.')))" 2>&1)
if [ -n "$DUPES_ERRS" ]; then
  while IFS= read -r line; do err "task dupes: $line"; done <<EOF
$DUPES_ERRS
EOF
else
  ok "task dupes: task-dupes-protocol.md, task_dupes.py and the four citing files agree"
fi

# --- 38. The AI tells are one schema (v4.29.0) -----------------------------------
# A tell, its strength, a verdict or a command added to ai_tells.py or to references/ai-tells.md alone would have the
# gate act on a tell the protocol never explains, or the checker look for one the script never lists. Also: the
# quality gate, the checker, knowledge-library and CBI cite the protocol; the gate and the HT workflow name the
# script; GB-5 names the seed list, and the seed list reads with at least 20 pairs.
TELLS_ERRS=$(python3 -c "import sys; sys.path.insert(0, 'scripts'); import ai_tells; print('\n'.join(ai_tells.check_protocol('.')))" 2>&1)
if [ -n "$TELLS_ERRS" ]; then
  while IFS= read -r line; do err "ai tells: $line"; done <<EOF
$TELLS_ERRS
EOF
else
  ok "ai tells: ai-tells.md, ai_tells.py, the seed list and the five citing files agree"
fi

# --- 39. The hypothesis bank is one schema (v4.30.0) ----------------------------
# A status, a reason class, a verdict, a finding, a signal, a research kind, a place, a field or a command added to
# hypothesis_bank.py or to hypothesis-bank-protocol.md alone would have the skill act on a value the protocol never
# explains — a decision written under a status nobody defined. Also: the skill names the script, and the skills that
# hand hypotheses over or take them back (brainstorm-features, cjm-research, product-research, feedback-triage,
# experiment-tracker, decision-log) and persistent-storage.md cite the bank.
BANK_ERRS=$(python3 -c "import sys; sys.path.insert(0, 'scripts'); import hypothesis_bank; print('\n'.join(hypothesis_bank.check_protocol('.')))" 2>&1)
if [ -n "$BANK_ERRS" ]; then
  while IFS= read -r line; do err "hypothesis bank: $line"; done <<EOF
$BANK_ERRS
EOF
else
  ok "hypothesis bank: hypothesis-bank-protocol.md, hypothesis_bank.py and the eight citing files agree"
fi

# --- 10. Component counts in README ------------------------------------------
# "33 skills, 3 agents, …" lives in README alone since v3.20.0: the manifests'
# description is one sentence with no counts (check 1). Grep every count.
N_SKILLS=$(ls -d skills/*/ | wc -l | tr -d ' ')
N_AGENTS=$([ -d agents ] && ls agents/*.md 2>/dev/null | wc -l | tr -d ' ' || echo 0)
N_COMMANDS=$([ -d commands ] && ls commands/*.md 2>/dev/null | wc -l | tr -d ' ' || echo 0)
N_CONNECTORS=$([ -f .mcp.json ] && echo "$MCP_KEYS" | grep -c . || echo 0)
for f in README.md; do
  [ -f "$f" ] || continue
  grep -qF "$N_SKILLS skills"        "$f" || err "$f: does not state '$N_SKILLS skills' (actual count)"
  grep -qF "$N_AGENTS agents"        "$f" || err "$f: does not state '$N_AGENTS agents' (actual count)"
  grep -qF "$N_COMMANDS commands"    "$f" || err "$f: does not state '$N_COMMANDS commands' (actual count)"
  grep -qF "$N_CONNECTORS connectors" "$f" || err "$f: does not state '$N_CONNECTORS connectors' (actual count)"
  grep -qF "$N_HOOKS hooks"          "$f" || err "$f: does not state '$N_HOOKS hooks' (actual count)"
  grep -qF "| Commands | ✅ $N_COMMANDS, user-only | ✅ $N_COMMANDS, migrated" "$f" || err "$f: the host table's Commands row does not state $N_COMMANDS commands for both hosts"
done
ok "component counts: $N_SKILLS skills, $N_AGENTS agents, $N_COMMANDS commands, $N_CONNECTORS connectors, $N_HOOKS hooks"

echo
if [ $FAIL -eq 0 ]; then echo "✅ All consistency checks passed (v$PLUGIN_VER)"; else echo "❌ Consistency checks failed"; exit 1; fi
