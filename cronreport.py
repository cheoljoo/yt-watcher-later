"""cron(run_skill.sh) 실행 점검 자료와 AI 사용량 기록. 스킬 yt-cron-check 가 report 를 부른다.

  uv run cronreport.py snapshot start|end     # Claude·agy 의 5시간·7일 사용률 기록 (run_skill.sh)
  uv run cronreport.py agy logs/agy-session-….jsonl      # agy 세션 토큰 기록
  uv run cronreport.py claude logs/claude-session-….json # claude -p --output-format json 결과의 토큰 기록
  uv run cronreport.py report [--run 이름] [--psncs]      # 점검 자료 출력 (읽기 전용)

기록은 logs/usage.jsonl (git 에 올리지 않음). 실행 이름은 환경변수 YT_RUN(날짜_시분-도구). 기록 실패는 cron 에 영향을 주지 않는다.
토큰 = 입력(캐시 쓰기 포함) + 출력. 캐시 읽기는 따로 센다. 실행이 쓴 % = 끝 사용률 − 시작 사용률이라 같은 계정의 다른 사용도 섞인다."""
import argparse, collections, datetime, json, os, pathlib, re, sqlite3, subprocess, sys, tempfile

ROOT = pathlib.Path(__file__).resolve().parent
LOGS = ROOT / "logs"
USAGE = LOGS / "usage.jsonl"
DB = ROOT / "data" / "watchlater.db"


def now(): return datetime.datetime.now().isoformat(timespec="seconds")


def put(kind, **fields):
    LOGS.mkdir(exist_ok=True)
    with USAGE.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"run": os.environ.get("YT_RUN") or "manual", "at": now(), "kind": kind, **fields}, ensure_ascii=False) + "\n")


def records():
    out = []
    for line in USAGE.read_text(encoding="utf-8").split("\n") if USAGE.exists() else []:
        try: out.append(json.loads(line))
        except ValueError: pass
    return out


# ── 사용률 ──
def _cli(cmd, env=None):
    with tempfile.TemporaryDirectory() as td:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=90, cwd=td, env=env, stdin=subprocess.DEVNULL).stdout


def parse_claude(text, today=None):
    """'Current session: 29% used · resets Nov 30, 3:39pm (…)' → {"5h": {used, reset}, "7d": …}"""
    out, year = {}, (today or datetime.date.today()).year
    for key, label in (("5h", r"Current session"), ("7d", r"Current week \(all models\)")):
        m = re.search(label + r":\s*([\d.]+)% used(?:\s*·\s*resets ([^(\n]+))?", text)
        if not m: continue
        reset, raw = None, (m[2] or "").strip()
        for fmt in ("%Y %b %d, %I:%M%p", "%Y %b %d, %I%p"):
            try:
                d = datetime.datetime.strptime(f"{year} {raw}", fmt)
                if d.date() < (today or datetime.date.today()) - datetime.timedelta(days=30): d = d.replace(year=year + 1)
                reset = d.isoformat(timespec="minutes"); break
            except ValueError: pass
        out[key] = {"used": float(m[1]), "reset": reset}
    return out


def parse_agy(text, model=""):
    """agy /usage 의 '그룹<TAB>Five Hour|Weekly Limit Remaining<TAB>65%<TAB>시각' → 사용률(= 100 − 남음). 실행 모델이 속한 그룹만."""
    group = "Claude and GPT models" if re.search(r"claude|gpt", model, re.I) else "Gemini Models"
    out = {}
    for line in text.splitlines():
        p = line.split("\t")
        if len(p) < 3 or p[0].strip() != group: continue
        key = "5h" if p[1].startswith("Five Hour") else "7d" if p[1].startswith("Weekly") else None
        if not key: continue
        reset = None
        try:
            d = datetime.datetime.fromisoformat(p[3].strip().replace("Z", "+00:00"))
            if d.year > 2000: reset = d.astimezone().replace(tzinfo=None).isoformat(timespec="minutes")
        except (ValueError, IndexError): pass
        out[key] = {"used": 100 - float(p[2].strip().rstrip("%")), "reset": reset}
    return out


def usage_now():
    out = {}
    try:
        import action_report
        out["claude"] = parse_claude(_cli(["claude", "-p", "/usage", "--setting-sources", "", "--no-session-persistence"], action_report.claude_env()))
    except Exception as ex: out["claude"] = {"error": str(ex)[:200]}
    try: out["agy"] = parse_agy(_cli(["agy", "-p", "/usage"]), os.environ.get("YT_MODEL", "") if os.environ.get("YT_ENGINE") == "agy" else "")
    except Exception as ex: out["agy"] = {"error": str(ex)[:200]}
    return out


# ── 토큰 ──
def agy_tokens(path):
    """agy stream-json 기록의 마지막 result 줄."""
    for line in reversed(pathlib.Path(path).read_text(encoding="utf-8", errors="ignore").split("\n")):
        try: u = json.loads(line)["result"]["usage"]
        except (ValueError, KeyError, TypeError): continue
        return {"input": u.get("input_tokens", 0), "output": u.get("output_tokens", 0), "cache_read": u.get("cache_read_tokens", 0)}
    return None


def claude_tokens(j):
    """claude -p --output-format json 결과. 보조 모델까지 든 modelUsage 를 우선."""
    used = (j or {}).get("modelUsage") or {}
    if used:
        s = lambda k: sum(m.get(k, 0) or 0 for m in used.values())
        return {"input": s("inputTokens") + s("cacheCreationInputTokens"), "output": s("outputTokens"), "cache_read": s("cacheReadInputTokens")}
    u = (j or {}).get("usage")
    if not u: return None
    return {"input": (u.get("input_tokens") or 0) + (u.get("cache_creation_input_tokens") or 0), "output": u.get("output_tokens") or 0,
            "cache_read": u.get("cache_read_input_tokens") or 0}


def add_claude(j, label):
    """action_report 등이 claude 결과를 받을 때마다 호출. 어떤 오류도 밖으로 내지 않는다."""
    try:
        t = claude_tokens(j)
        if t: put("tokens", tool="claude", label=label, **t)
    except Exception: pass


# ── 점검 자료 ──
def runs():
    """logs/run-<이름>.log → 이름 목록(오래된 순)."""
    return sorted(p.name[4:-4] for p in LOGS.glob("run-*.log"))


def run_window(text):
    start = re.search(r"===== (\S+ \S+) 시작", text)
    end = re.search(r"===== (\S+ \S+) 종료", text)
    return (start and start[1].replace(" ", "T")), (end and end[1].replace(" ", "T"))


def run_tokens(run, start, end):
    """{도구: {input, output, cache_read, calls}} — 기록이 없는 예전 실행의 agy 는 세션 파일(이름의 시각)에서 읽는다."""
    got = [r for r in records() if r["run"] == run and r["kind"] == "tokens"]
    if not any(r["tool"] == "agy" for r in got) and start:
        for p in sorted(LOGS.glob("agy-session-*.jsonl")):
            m = re.search(r"(\d{4}-\d\d-\d\d)-(\d\d)(\d\d)(\d\d)", p.name)
            if m and start <= f"{m[1]}T{m[2]}:{m[3]}:{m[4]}" <= (end or "9999"):
                t = agy_tokens(p)
                if t: got.append({"tool": "agy", **t})
    out = {}
    for tool in ("claude", "agy"):
        rows = [r for r in got if r["tool"] == tool]
        out[tool] = {k: sum(r.get(k, 0) for r in rows) for k in ("input", "output", "cache_read")} | {"calls": len(rows)}
    return out


def used_by_run(a, b, at_end):
    """시작 a, 끝 b 사용률 → 표시 글."""
    if not a or not b: return "기록 없음"
    rolled = b["used"] < a["used"] or bool(a.get("reset") and at_end and a["reset"] <= at_end[:16] and a["used"] > 0)
    if rolled: return f"창이 초기화됨 (끝 {b['used']:g}%)"
    return f"{b['used'] - a['used']:g}%p ({a['used']:g}% → {b['used']:g}%)"


def usage_report(run, start, end):
    n = lambda v: f"{v:,}"
    tok = run_tokens(run, start, end)
    snaps = {r["phase"]: r for r in records() if r["run"] == run and r["kind"] == "snapshot"}
    a, b = snaps.get("start"), snaps.get("end")
    out = ["## AI 토큰", "| 도구 | 입력 | 출력 | 합계 | 캐시 읽기 | 세션·호출 |", "|---|---|---|---|---|---|"]
    for tool, t in tok.items():
        out.append(f"| {tool} | {n(t['input'])} | {n(t['output'])} | {n(t['input'] + t['output'])} | {n(t['cache_read'])} | {t['calls']} |")
    s = {k: sum(t[k] for t in tok.values()) for k in ("input", "output", "cache_read", "calls")}
    out.append(f"| **합계** | {n(s['input'])} | {n(s['output'])} | **{n(s['input'] + s['output'])}** | {n(s['cache_read'])} | {s['calls']} |")
    out += ["", "## 이 실행이 쓴 사용률 (끝 − 시작, 같은 계정의 다른 사용 포함, 정수 % 단위)", "| 도구 | 5시간 | 7일 |", "|---|---|---|"]
    for tool in ("claude", "agy"):
        cells = [used_by_run(a and a.get(tool, {}).get(k), b and b.get(tool, {}).get(k), b and b["at"]) for k in ("5h", "7d")]
        out.append(f"| {tool} | {cells[0]} | {cells[1]} |")
    if not a or not b: out.append(f"\n(시작·끝 사용률 기록: 시작 {'있음' if a else '없음'}, 끝 {'있음' if b else '없음'} — 없으면 이 실행의 %는 알 수 없음. 토큰 수로 추정하지 않는다.)")
    cur = usage_now()
    out += ["", f"## 지금 사용률 ({now()})", "| 도구 | 5시간 | 초기화 | 7일 | 초기화 |", "|---|---|---|---|---|"]
    for tool in ("claude", "agy"):
        c = cur.get(tool, {})
        cell = lambda k: (f"{c[k]['used']:g}%", c[k].get("reset") or "-") if k in c else ("확인 못함", "-")
        out.append(f"| {tool} | {' | '.join(cell('5h'))} | {' | '.join(cell('7d'))} |")
    return "\n".join(out)


def net_rows(run=None):
    """결과 메일용: (점검 표 [(이름, 정상?, 이유)], 한 줄 설명, 문제 있었나). 기록이 없으면 None."""
    got = [r for r in records() if r["kind"] in ("netcheck", "netfail")]
    run = run or next((r["run"] for r in reversed(got) if r["run"] != "manual"), None)
    chk = [r for r in got if r["run"] == run and r["kind"] == "netcheck"]
    fail = [r for r in got if r["run"] == run and r["kind"] == "netfail"]
    if not chk and not fail: return None
    rows, notes = [], []
    if chk:
        c = chk[-1]; rows = [(h["name"], h["ok"], h["why"]) for h in c["hosts"].values()]
        if c["tries"] > 1: notes.append(f"점검 {c['tries']}번" + (" 끝에 돌아옴" if c["ok"] else " 모두 실패"))
        if not c["ok"]: notes.append("꼭 필요한 곳에 닿지 못해 실행을 건너뜀")
    f = fail[-1] if fail else None
    if f and f["total"]: notes.append(f"못 받은 것 {f['total']}건(" + ", ".join(f"{h} {sum(c.values())}" for h, c in f["hosts"].items()) + ")")
    bad = any(not ok for _, ok, _ in rows) or bool(f and f["total"])
    return rows, " · ".join(notes), bad


def usage_rows(run=None):
    """결과 메일의 'AI 사용량' 표: (실행 이름, [(항목, claude 값, agy 값)]). 기록(logs/usage.jsonl)만 읽고 사용률을 새로 묻지 않는다. 기록이 없으면 None."""
    got = records()
    run = run or next((r["run"] for r in reversed(got) if r["run"] != "manual"), None)
    if not any(r["run"] == run for r in got): return None
    tok = run_tokens(run, None, None)
    snaps = {r["phase"]: r for r in got if r["run"] == run and r["kind"] == "snapshot"}
    a, b = snaps.get("start"), snaps.get("end")
    tools = ("claude", "agy")
    row = lambda label, f: (label, *[f(t) for t in tools])
    def used(k): return lambda t: used_by_run(a and a.get(t, {}).get(k), b and b.get(t, {}).get(k), b and b["at"])
    def level(k):
        def f(t):
            c = b and b.get(t, {}).get(k)
            if not c: return "기록 없음"
            r = c.get("reset")
            return f"{c['used']:g}%" + (f" (초기화 {r[5:16].replace('T', ' ')})" if r else "")
        return f
    return run, [row("토큰(입력+출력)", lambda t: f"{tok[t]['input'] + tok[t]['output']:,}"),
                 row("입력 / 출력", lambda t: f"{tok[t]['input']:,} / {tok[t]['output']:,}"),
                 row("캐시 읽기", lambda t: f"{tok[t]['cache_read']:,}"),
                 row("세션·호출", lambda t: f"{tok[t]['calls']}"),
                 row("이번 실행이 쓴 5시간", used("5h")), row("이번 실행이 쓴 7일", used("7d")),
                 row("끝난 때 5시간 사용", level("5h")), row("끝난 때 7일 사용", level("7d"))]


def net_report(run):
    """## 네트워크 — 시작 전 점검과 이번 실행에서 못 받은 것."""
    got = [r for r in records() if r["run"] == run and r["kind"] in ("netcheck", "netfail")]
    if not got: return "## 네트워크\n- 점검 기록 없음(이 기능이 생기기 전 실행이거나 점검을 건너뜀)"
    out = ["## 네트워크"]
    for r in got:
        if r["kind"] == "netcheck":
            down = [h["name"] + f"({h['why']})" for h in r["hosts"].values() if not h["ok"]]
            out.append(f"- 시작 전 점검 {r['tries']}번 · {'통과' if r['ok'] else '**실패(실행 건너뜀)**'}" + (f" · 닿지 않은 곳: {', '.join(down)}" if down else " · 모든 곳 정상") + (f" · 기다린 뒤 돌아온 곳: {', '.join(r['recovered'])}" if r.get("recovered") else ""))
        else:
            out.append(f"- 못 받은 것 {r['total']}건 · 서버 오류 응답 {r['http']}건" + (" — " + ", ".join(f"{h} {dict(c)}" for h, c in r["hosts"].items()) if r["total"] else ""))
    return "\n".join(out)


def db_report(start):
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    q = lambda s, *a: con.execute(s, a).fetchall()
    one = lambda s, *a: q(s, *a)[0][0]
    out = [f"## DB (실행 시작 {start} 이후 · 지금 DB 기준)",
           f"- 분석 {one('SELECT count(*) FROM analysis_runs WHERE run_at>=?', start)}건 · 영상 상태 {dict(q('SELECT status, count(*) FROM videos GROUP BY status'))}",
           f"- 입력 반영 {one('SELECT count(*) FROM inbox_applied WHERE applied_at>=?', start)}건 (거부 {one('SELECT count(*) FROM inbox_applied WHERE applied_at>=? AND NOT ok', start)})",
           f"- AI 의견 {one('SELECT count(*) FROM opinions WHERE ai_at>=?', start)}건 · 대기 {one('SELECT count(*) FROM opinions WHERE coalesce(my_opinion,?)<>? AND coalesce(ai_reply,?)=?', '', '', '', '')}",
           f"- 댓글 AI 응답 {one('SELECT count(*) FROM page_comments WHERE ai_at>=?', start)}건 · 대기 {one('SELECT count(*) FROM page_comments WHERE ai_requested=1 AND coalesce(ai_reply,?)=?', '', '')}",
           f"- 전날의 큰 경제 사건 {q('SELECT date, region, title FROM day_events WHERE searched_at>=? ORDER BY 1, 2', start) if q('SELECT 1 FROM sqlite_master WHERE name=?', 'day_events') else []}",
           f"- 부자들 {q('SELECT tier, count(*) FROM rich_ideas WHERE created_at>=? GROUP BY tier', start)} · 확인 판정 {one('SELECT count(*) FROM checks WHERE checked_at>=?', start)}건",
           f"- 액션 보고서: 완료 {q('SELECT video_id, status FROM action_reports WHERE done_at>=?', start)} · 대기 {q('SELECT video_id, attempts, error FROM action_reports WHERE on_flag=1 AND done_at IS NULL')}"]
    for vid, reply in q("SELECT video_id, ai_reply FROM opinions WHERE ai_at>=?", start):
        out.append(f"  - 의견 {vid}: {len(reply or ''):,}자 · 링크 {len(re.findall(r'https?://', reply or ''))} · 남은 중계 주소 {len(re.findall('grounding-api-redirect', reply or ''))}")
    new = q("SELECT name FROM indicators WHERE first_seen_at>=? AND active=1 AND (source IS NULL OR source='none' OR symbol='')", start)
    out.append(f"- 새 지표 중 자료원이 없는 것(값이 안 쌓임) {len(new)}개: {', '.join(r[0] for r in new[:15])}")
    got = q("SELECT id, transcript_status, transcript_attempts, transcript_lang FROM videos WHERE processed_at>=? AND transcript_attempts>1", start)
    out.append(f"- 자막 재시도 결과 (id, 상태, 시도 수, 언어): {got}")
    out.append(f"- 자막 재시도 대기 (id, 예정일): {q('SELECT id, transcript_retry_at FROM videos WHERE transcript_status=? ORDER BY 2', 'pending_retry')}")
    return "\n".join(out)


def log_report(run):
    from mailreport import PROBLEM
    path = LOGS / f"run-{run}.log"
    text = path.read_text(encoding="utf-8", errors="ignore")
    start, end = run_window(text)
    mins = ""
    if start and end: mins = f" · {(datetime.datetime.fromisoformat(end) - datetime.datetime.fromisoformat(start)).seconds // 60}분"
    out = [f"# cron 실행 {run}", f"시작 {start} · 종료 {end or '종료 줄 없음(실행 중이거나 중단)'}{mins}", "", "## 실행 로그", "```"]
    out += [l[:300] for l in text.rstrip().split("\n") if not l.startswith(("   수집 진행", "  "))]
    out.append("```")
    bad = [l[:300] for l in text.split("\n") if PROBLEM.search(l) and not l.startswith('{"event"')]
    out.append(f"- 문제로 보이는 로그 줄 {len(bad)}개" + "".join(f"\n  - {l}" for l in bad[:10]))
    for p in sorted(LOGS.glob(f"collect-{run[:10]}.log")):
        c = p.read_text(encoding="utf-8", errors="ignore")
        out.append(f"- 수집 로그 {p.name}: 429 대기 영상 {len(set(re.findall(r'^.(\S+?). 429 ->', c, re.M)))}개 · 대체 방법으로 받음 {len(re.findall('youtube-transcript-api 로 받음', c))}건")
    return "\n".join(out), start, end


def psncs_report():
    try:
        import inbox_apply as ia
        return "## 서비스 서버(psncs)\n```\n" + ia.remote(ia.conf(),
            "git log -1 --format='%h %s'; date '+%F %R'; ls -l --time-style=+%F_%R data/watchlater.db reports/index.html | awk '{print $6, $7}'; "
            "tail -n 1 logs/service*.log; systemctl --user is-active yt-opinion") + "```"
    except Exception as ex: return f"## 서비스 서버(psncs)\n확인 못함: {str(ex)[-300:]}"


def report(run=None, psncs=False):
    names = runs()
    if not names: return "실행 로그(logs/run-*.log)가 없습니다."
    run = run or names[-1]
    head, start, end = log_report(run)
    parts = [head, net_report(run), db_report(start or run[:10]), usage_report(run, start, end)]
    i = names.index(run)
    if i:
        prev = names[i - 1]
        _, s0, e0 = log_report(prev)
        t = run_tokens(prev, s0, e0)
        mins = f"{(datetime.datetime.fromisoformat(e0) - datetime.datetime.fromisoformat(s0)).seconds // 60}분" if s0 and e0 else "?"
        parts.append(f"## 비교: 직전 실행 {prev}\n- 시간 {mins} · 토큰(입력+출력) " + " · ".join(f"{k} {v['input'] + v['output']:,}" for k, v in t.items()))
    git = subprocess.run(["git", "-C", str(ROOT), "log", "-1", "--format=%h %s"], capture_output=True, text=True).stdout.strip()
    parts.append(f"## 개발 서버(birkin)\n- 코드 {git}\n- cron 줄: " + " / ".join(l for l in subprocess.run(["crontab", "-l"], capture_output=True, text=True).stdout.splitlines() if "run_skill.sh" in l and not l.startswith("#")))
    if psncs: parts.append(psncs_report())
    return "\n\n".join(parts)


def main():
    ap = argparse.ArgumentParser(); sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("snapshot"); s.add_argument("phase", choices=("start", "end"))
    for name in ("agy", "claude"): sub.add_parser(name).add_argument("file")
    s = sub.add_parser("report"); s.add_argument("--run"); s.add_argument("--psncs", action="store_true")
    a = ap.parse_args()
    if a.cmd == "report": print(report(a.run, a.psncs)); return
    try:
        if a.cmd == "snapshot":
            u = usage_now(); put("snapshot", phase=a.phase, **u)
            print(f"사용률 기록({a.phase}): " + " · ".join(f"{t} " + "/".join(f"{k} {v[k]['used']:g}%" for k in ("5h", "7d") if k in v) for t, v in u.items()))
            return
        t = agy_tokens(a.file) if a.cmd == "agy" else claude_tokens(json.loads(pathlib.Path(a.file).read_text(encoding="utf-8")))
        if t: put("tokens", tool=a.cmd, label=pathlib.Path(a.file).name, **t)
    except Exception as ex:
        print(f"사용량 기록 건너뜀: {str(ex)[:200]}")


if __name__ == "__main__":
    main()
