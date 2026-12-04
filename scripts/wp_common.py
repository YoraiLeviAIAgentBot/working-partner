"""Shared helpers for the working-partner method hooks. Stdlib only.

Every public entry point is wrapped by run_safely(): any error or timeout ends
with exit 0 and no output, so a hook can never break the session.
"""
import json, os, re, subprocess, sys, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INNER_ENV = "WP_METHOD_INNER"

ENV_MAP = {  # env var -> (config key, type)
    "WP_METHOD_MODEL": ("model", str),
    "WP_METHOD_MIN_CHARS": ("min_chars", int),
    "WP_METHOD_MIN_REPLY_CHARS": ("min_reply_chars", int),
    "WP_METHOD_MAX_BLOCKS": ("max_blocks_per_session", int),
    "WP_METHOD_REHEARSE_ROUNDS": ("rehearse_rounds", int),
    "WP_METHOD_SKIP_REVIEW_AFTER_NOTE": ("skip_review_after_note", lambda v: v.lower() in ("1", "true", "on", "yes")),
    "WP_METHOD_CORRECTIONS": ("corrections_file", str),
    "WP_METHOD_LOG": ("log_file", str),
    "WP_METHOD_TIMEOUT_S": ("timeout_s", float),
    "WP_METHOD_PROFILE": ("profile_file", str),
    "WP_METHOD_EXAMPLES": ("examples_file", str),
}
SESSION_KEYS = ("picker_model", "picker_effort", "review_rounds", "max_picks", "review_max_picks", "context_turns", "review_max_fire_share", "review_min_confidence", "review_level", "review_gap_max")
PICKER_ENV = {"WP_PICKER_MODEL": "picker_model", "WP_PICKER_EFFORT": "picker_effort"}  # this process only

SECRET_RE = re.compile(
    r"(sk-[A-Za-z0-9_\-]{12,}|AKIA[0-9A-Z]{16}|AIza[0-9A-Za-z_\-]{20,}|AQ\.[A-Za-z0-9_\-]{20,}"
    r"|gh[pousr]_[A-Za-z0-9]{20,}|xox[abpr]-[A-Za-z0-9\-]{10,}|eyJ[A-Za-z0-9_\-]{20,}\.[A-Za-z0-9_\-.]+"
    r"|(?i:password|passwd|secret|token|api[_-]?key)\s*[:=]\s*\S+|[A-Za-z0-9+/_\-]{40,})")


def scrub(text):
    return SECRET_RE.sub("[redacted]", text or "")


def project_dir():
    return os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()


def expand(path):
    if not path:
        return path
    data = os.environ.get("CLAUDE_PLUGIN_DATA") or os.path.expanduser("~/.claude/working-partner")
    path = path.replace("${CLAUDE_PLUGIN_ROOT}", ROOT).replace("${CLAUDE_PLUGIN_DATA}", data)
    path = os.path.expanduser(os.path.expandvars(path))
    return path if os.path.isabs(path) else os.path.join(project_dir(), path)


def load_config():
    """Defaults (config/method.json) < project .claude/working-partner.json < env vars."""
    with open(os.path.join(ROOT, "config", "method.json")) as f:
        cfg = json.load(f)
    user = os.path.join(project_dir(), ".claude", "working-partner.json")
    if os.path.isfile(user):
        with open(user) as f:
            over = json.load(f)
        hooks = dict(cfg.get("hooks", {}), **over.pop("hooks", {}))
        cfg.update(over)
        cfg["hooks"] = hooks
    for var, (key, typ) in ENV_MAP.items():
        if os.environ.get(var):
            cfg[key] = typ(os.environ[var])
    if os.environ.get("WP_METHOD_ENABLED", "").lower() in ("0", "false", "off", "no"):
        cfg["hooks"] = {"input": False, "review": False, "brief": False, "context_guard": False}
    for name in ("input", "review", "brief", "context_guard"):
        v = os.environ.get("WP_METHOD_" + name.upper())
        if v:
            cfg["hooks"][name] = v.lower() not in ("0", "false", "off", "no")
    return cfg


def session_file(sid):
    safe = re.sub(r"[^A-Za-z0-9_-]", "", sid or "")[:64]
    base = os.environ.get("WP_SESSIONS_DIR") or os.path.expanduser("~/.claude/working-partner/sessions")
    return os.path.join(base, safe + ".json") if safe else None


def apply_session(cfg, sid):
    """Per-session layer on top of load_config: ~/.claude/working-partner/sessions/<session_id>.json (SESSION_KEYS only),
    then env WP_PICKER_MODEL / WP_PICKER_EFFORT. Another session id never sees this file."""
    p = session_file(sid)
    if p and os.path.isfile(p):
        try:
            with open(p) as f:
                over = json.load(f)
            cfg.update({k: v for k, v in over.items() if k in SESSION_KEYS})
        except (OSError, ValueError):
            pass
    for var, key in PICKER_ENV.items():
        if os.environ.get(var):
            cfg[key] = os.environ[var]
    return cfg


def log(cfg, row):
    path = expand(cfg.get("log_file"))
    if not path:
        return
    os.makedirs(os.path.dirname(path), exist_ok=True)
    row = dict({"ts": time.strftime("%Y-%m-%dT%H:%M:%S%z")}, **row)
    for k in ("note", "objection"):
        if isinstance(row.get(k), str):
            row[k] = scrub(row[k])[:600]
    with open(path, "a") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def read_log(cfg):
    path = expand(cfg.get("log_file"))
    rows = []
    if path and os.path.isfile(path):
        with open(path) as f:
            for line in f:
                try:
                    rows.append(json.loads(line))
                except ValueError:
                    pass
    return rows


def _text(content):
    if isinstance(content, str):
        return content
    out = []
    for b in content or []:
        if isinstance(b, dict) and b.get("type") == "text":
            out.append(b.get("text", ""))
    return "\n".join(out)


def transcript_turns(path, limit, per_turn=700):
    """Last `limit` user/assistant text turns from the session JSONL, oldest first."""
    turns = []
    if not path or not os.path.isfile(os.path.expanduser(path)):
        return turns
    with open(os.path.expanduser(path)) as f:
        for line in f:
            try:
                d = json.loads(line)
            except ValueError:
                continue
            if d.get("type") not in ("user", "assistant") or d.get("isMeta"):
                continue
            text = _text((d.get("message") or {}).get("content")).strip()
            text = re.sub(r"(?s)^(<(local-command-caveat|command-name|command-message|command-args|local-command-stdout)>.*?</\2>\s*)+", "", text).strip()
            if not text or text.startswith("<"):  # tool results, reminders, commands (his text after a slash command is kept)
                continue
            turns.append((d["type"], scrub(text)[:per_turn]))
    return turns[-limit:] if limit else turns


def format_turns(turns):
    return "\n".join(f"[{who}] {text}" for who, text in turns) or "(none)"


def matches(patterns, text):
    return any(re.search(p, text or "", re.I) for p in patterns or [])


def ask_model(cfg, system, prompt):
    """One call to the small model via the claude CLI.
    Returns (text, cost_usd, ms, error); on failure text is None and error is a short masked reason."""
    env = dict(os.environ, **{INNER_ENV: "1"})
    inner = os.path.expanduser("~/.claude/working-partner/inner")  # empty cwd: no project settings, no CLAUDE.md
    os.makedirs(inner, exist_ok=True)
    cmd = ["claude", "-p", "--model", str(cfg.get("model", "haiku")), "--no-session-persistence",
           "--strict-mcp-config", "--setting-sources", "project", "--tools", "",
           "--disable-slash-commands", "--system-prompt", system, "--output-format", "json"]
    if cfg.get("effort"):
        cmd += ["--effort", str(cfg["effort"])]
    t = time.time()
    try:
        r = subprocess.run(cmd, input=prompt, capture_output=True, text=True, cwd=inner, env=env,
                           timeout=float(cfg.get("timeout_s", 20)))
    except subprocess.TimeoutExpired:
        return None, None, int((time.time() - t) * 1000), f"timeout after {cfg.get('timeout_s', 20)} s"
    except Exception as e:
        return None, None, int((time.time() - t) * 1000), type(e).__name__
    ms = int((time.time() - t) * 1000)
    try:
        data = json.loads(r.stdout or "{}")
    except ValueError:
        data = {}
    if r.returncode != 0 or data.get("is_error") or not data:
        why = (data.get("result") if isinstance(data.get("result"), str) else "") or r.stderr or r.stdout
        return None, data.get("total_cost_usd"), ms, scrub(f"rc={r.returncode}: {why}".strip())[:200]
    return (data.get("result") or "").strip(), data.get("total_cost_usd"), ms, None


def is_system_prompt(cfg, text):
    """True for harness-injected prompts (helper notifications, scheduled tasks, other sessions)."""
    return matches(cfg.get("system_prompt_patterns"), text or "")


def last_user_raw(path):
    """The last user-role text in the transcript, wrappers included (tool results excluded)."""
    last = ""
    if not path or not os.path.isfile(os.path.expanduser(path)):
        return last
    with open(os.path.expanduser(path)) as f:
        for line in f:
            try:
                d = json.loads(line)
            except ValueError:
                continue
            if d.get("type") != "user":
                continue
            c = (d.get("message") or {}).get("content")
            if isinstance(c, list) and any(isinstance(b, dict) and b.get("type") == "tool_result" for b in c):
                continue
            t = _text(c).strip()
            if t:
                last = t
    return last


def show_pre(out, hook_input):
    """With show_status on, also show the person what a before-reply hook gave the agent (systemMessage)."""
    try:
        hso = out.get("hookSpecificOutput") or {}
        if hso.get("hookEventName") != "UserPromptSubmit" or not hso.get("additionalContext") or out.get("systemMessage"):
            return out
        cfg = apply_session(load_config(), hook_input.get("session_id", ""))
        if not cfg.get("show_status", False):
            return out
        text = " ".join(hso["additionalContext"].split())
        return dict(out, systemMessage="before reply: " + (text[:400] + ("..." if len(text) > 400 else "")))
    except Exception:
        return out


def run_safely(main):
    if os.environ.get(INNER_ENV) == "1":
        sys.exit(0)
    try:
        hook_input = json.loads(sys.stdin.read() or "{}")
        out = main(hook_input)
        if out:
            sys.stdout.write(json.dumps(show_pre(out, hook_input)))
    except BaseException:  # never break the session
        pass
    sys.exit(0)


STOP = set("a an the and or but if of to in on for with at by from is are was were be been it this that "
           "these those i you we he she they me my your our do does did not no so as can will would should "
           "what how why when where which who about into than then there here just also have has had".split())


def words(text):
    return {w for w in re.findall(r"[a-z][a-z'\-]{2,}", (text or "").lower()) if w not in STOP}


def read_file(cfg, key, limit=4000):
    path = expand(cfg.get(key))
    if path and os.path.isfile(path):
        with open(path) as f:
            return f.read()[:limit]
    return ""


def similar_examples(cfg, query, k=None):
    """Top-k examples by word overlap (Jaccard) with the query. Stdlib, no index."""
    k = int(cfg.get("examples_k", 3) if k is None else k)
    path = expand(cfg.get("examples_file"))
    if not path or not os.path.isfile(path) or k <= 0:
        return []
    q = words(query)
    scored = []
    with open(path) as f:
        for line in f:
            try:
                ex = json.loads(line)
            except ValueError:
                continue
            w = words(ex.get("situation", "") + " " + ex.get("agent_reply_excerpt", ""))
            if q and w:
                score = len(q & w) / len(q | w)
                if score > 0:
                    scored.append((score, ex))
    scored.sort(key=lambda s: -s[0])
    return [ex for _, ex in scored[:k]]


def format_examples(exs):
    if not exs:
        return "(none close enough; ask from the method alone)"
    return "\n".join(f"- Situation: {e.get('situation','')}\n  Agent said: {e.get('agent_reply_excerpt','')}\n"
                     f"  Question the person asked: {e.get('question_asked','')}" for e in exs)


def primer():
    with open(os.path.join(ROOT, "scripts", "method_primer.md")) as f:
        return f.read()


def parse_judgment(text, max_q):
    """Parse the judge's JSON. Returns dict(goal, phase, phase_reason, questions); questions [] on PASS/SKIP."""
    out = {"goal": None, "phase": None, "phase_reason": None, "questions": []}
    if not text:
        return out
    m = re.search(r"\{.*\}", text, re.S)
    data = None
    if m:
        try:
            data = json.loads(m.group(0))
        except ValueError:
            data = None
    if isinstance(data, dict):
        out.update({k: str(data.get(k))[:300] if data.get(k) else None for k in ("goal", "phase_reason")})
        ph = str(data.get("phase") or "").lower()
        out["phase"] = ph if ph in ("explore", "exploit") else None
        qs = data.get("questions") or []
        if isinstance(qs, str):
            qs = [qs]
    elif re.match(r"^\s*(PASS|SKIP)\b", text):
        return out
    else:
        qs = [re.sub(r"^\s*(?:[-*\u2022]|\d+[.)])\s*", "", l).strip() for l in text.splitlines()]
    out["questions"] = [q.strip().strip('"') for q in qs if isinstance(q, str) and q.strip().endswith("?")
                        and 8 <= len(q.strip()) <= 300][:max_q]
    return out


def qids(session, kind, n):
    """Stable ids for logged questions, so an eval can score each one later."""
    stamp = time.strftime("%H%M%S")
    return [f"{(session or 'nosession')[:8]}-{kind}-{stamp}-{i + 1}" for i in range(n)]


def session_history(cfg, sid):
    """Phases and turn count from this session's earlier log rows (for tapering)."""
    rows = [r for r in read_log(cfg) if r.get("session") == sid and r.get("hook") == "input"
            and r.get("skipped") != "system_prompt"]
    phases = [r.get("phase") for r in rows if r.get("phase")]
    return len(rows), phases


def state_path(cfg, sid):
    base = os.path.dirname(expand(cfg.get("log_file")) or os.path.expanduser("~/.claude/working-partner/x"))
    safe = re.sub(r"[^A-Za-z0-9_-]", "", sid or "nosession")[:64]
    return os.path.join(base, "state", safe + ".json")


def load_state(cfg, sid):
    p = state_path(cfg, sid)
    if os.path.isfile(p):
        with open(p) as f:
            return json.load(f)
    return {}


def save_state(cfg, sid, st):
    p = state_path(cfg, sid)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w") as f:
        json.dump(st, f)


def recent_picks(cfg, sid, n):
    """Bank ids picked in this session's last n bank turns."""
    out = []
    for row in [r for r in read_log(cfg) if r.get("session") == sid and r.get("mode") == "bank"][-n:]:
        out += row.get("picks") or []
    return out


def _parse_bank_file(path, rows, princ):
    """Apply one bank file on top of rows (dict id -> tuple) and princ (dict key -> text). Later wins."""
    try:
        with open(path) as f:
            lines = f.read().splitlines()
    except OSError:
        return
    for line in lines:
        line = line.strip()
        if line.startswith("# P:"):
            key, _, text = line[4:].partition("|")
            if key.strip() and text.strip():
                princ[key.strip()] = text.strip()
        elif line.startswith("#") or not line:
            continue
        elif re.match(r"^-\s*[A-Za-z0-9_]+\s*$", line):
            rows.pop(line[1:].strip(), None)
        else:
            parts = [x.strip() for x in line.split("|")]
            if len(parts) >= 3 and parts[0]:
                rows[parts[0]] = tuple(parts[:4])


def bank_files(cfg):
    """Layer order, later wins: plugin default, user, project, then config question_bank_files."""
    files = [expand(cfg.get("question_bank_file", "${CLAUDE_PLUGIN_ROOT}/question_bank.md")),
             os.path.expanduser("~/.claude/working-partner/question_bank.md"),
             os.path.join(project_dir(), ".claude", "working-partner", "question_bank.md")]
    return files + [expand(x) for x in cfg.get("question_bank_files") or []]


def load_bank(cfg):
    """The one bank loader for all hooks. Returns (rows, principles): rows = list of (id, question, when, principle),
    principles = list of 'key | text' strings. A row with a known id overrides it; a line '-q04' removes q04;
    '# P:key | text' adds or overrides a principle."""
    rows, princ = {}, {}
    for path in bank_files(cfg):
        _parse_bank_file(path, rows, princ)
    return list(rows.values()), ["%s | %s" % kv for kv in princ.items()]
