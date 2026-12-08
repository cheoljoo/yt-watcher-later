"""네트워크 점검: 작업을 시작하기 전에 필요한 곳에 닿는지 보고, 안 되면 기다렸다 다시 본다. 실행이 끝난 뒤에는 못 받은 것을 모아 알린다.

  uv run netcheck.py                      # 한 번 점검해서 표로 보여 줌
  uv run netcheck.py wait --tool agy      # run_skill.sh 가 시작할 때: 꼭 필요한 곳이 안 되면 기다렸다 재시도, 끝까지 안 되면 종료코드 1
  uv run netcheck.py summary              # 이번 실행(YT_RUN)에서 못 받은 것을 모아 한 줄로(실행 끝에 run_skill.sh 가 부름)

꼭 필요한 곳 = 쓰는 AI(claude: api.anthropic.com, agy: daily-cloudcode-pa.googleapis.com). 나머지(YouTube·FRED·Yahoo·ECOS·뉴욕 연준·GitHub·메일 서버)는 안 되면 알리기만 하고 계속한다.
기다리는 횟수·간격: config.toml netcheck_tries(기본 4)·netcheck_wait_sec(기본 120) 또는 환경변수 NETCHECK_TRIES·NETCHECK_WAIT.
연습: NETCHECK_FAKE_DOWN=agy,fred 처럼 주면 그 곳이 안 되는 것으로 본다(실제 접속은 하지 않음).
점검 결과는 logs/usage.jsonl 에 남겨 결과 메일과 cron 점검(cronreport.py)이 보여 준다."""
import argparse, collections, os, pathlib, smtplib, socket, sys, time, tomllib, urllib.error, urllib.request
import netfail

ROOT = pathlib.Path(__file__).resolve().parent
# (키, 이름, 주소 또는 host:port, 방식) — 방식 https: 주소가 풀리고 TLS 응답이 오면 정상(HTTP 오류 번호도 닿은 것으로 봄), tcp: 접속만
SITES = [("yt", "YouTube", "https://www.youtube.com/", "https"), ("fred", "FRED", "https://fred.stlouisfed.org/graph/fredgraph.csv?id=DFF&cosd=2026-11-01", "https"),
         ("yahoo", "Yahoo Finance", "https://query1.finance.yahoo.com/", "https"), ("ecos", "한국은행 ECOS", "https://ecos.bok.or.kr/", "https"),
         ("nyfed", "뉴욕 연준", "https://www.newyorkfed.org/", "https"), ("github", "GitHub(백업 push)", "https://github.com/", "https"),
         ("claude", "Claude API", "https://api.anthropic.com/", "https"), ("agy", "agy(Gemini)", "https://daily-cloudcode-pa.googleapis.com/", "https"),
         ("smtp", "사내 메일 서버", "SMTP", "tcp"), ("gmail", "Gmail SMTP", "smtp.gmail.com:465", "tcp")]
NEED = {"claude": "claude", "agy": "agy"}          # 도구 → 꼭 필요한 곳의 키
TIMEOUT = 10


def _conf():
    try: return tomllib.loads((ROOT / "config.toml").read_text(encoding="utf-8"))
    except Exception: return {}


def _smtp_target():
    import mailreport
    c = mailreport.read_env(mailreport.ENV_FILE)
    return (c.get("SMTP_HOST"), int(c.get("SMTP_PORT") or 25)) if c.get("SMTP_HOST") else None


def probe(site):
    """한 곳을 본다 → (정상?, 걸린 초, 실패 분류 또는 '')."""
    key, _, target, how = site
    if key in {x for x in os.environ.get("NETCHECK_FAKE_DOWN", "").split(",") if x}: return False, 0.0, "DNS(연습)"
    t0 = time.time()
    try:
        if how == "https":
            try:                                                          # 실제로 쓰는 요청과 같은 GET 으로(FRED 는 HEAD 에 답하지 않는다). 첫 바이트만 읽는다
                with urllib.request.urlopen(urllib.request.Request(target, headers={"User-Agent": "curl/8.5.0"}), timeout=TIMEOUT) as r: r.read(1)
            except urllib.error.HTTPError: pass                          # 서버가 답했으면 닿은 것
        else:
            if target == "SMTP":
                import mailreport
                if mailreport.smtp_relay_off(): return True, 0.0, "사용 안 함"
                t = _smtp_target()
                if not t: return True, 0.0, "설정 없음"
                host, port = t
            else: host, _, p = target.partition(":"); port = int(p)
            socket.create_connection((host, port), timeout=TIMEOUT).close()
        return True, time.time() - t0, ""
    except Exception as ex:
        return False, time.time() - t0, netfail.classify(ex)


def check_all():
    return {s[0]: (s[1],) + probe(s) for s in SITES}


def line(res, label=""):
    ok = [f"✅ {n}" for n, good, _, _ in res.values() if good]
    bad = [f"❌ {n}({why})" for n, good, _, why in res.values() if not good]
    return (label + " " if label else "") + " · ".join(bad + ok)


def cmd_check(a):
    res = check_all()
    for key, (name, good, sec, why) in res.items(): print(f"{'정상' if good else '실패':3s} {name:18s} {sec:5.1f}초 {why}")
    return 0 if all(g for _, g, _, _ in res.values()) else 1


def cmd_wait(a):
    c = _conf()
    tries = int(os.environ.get("NETCHECK_TRIES") or c.get("netcheck_tries", 4)); wait = float(os.environ.get("NETCHECK_WAIT") or c.get("netcheck_wait_sec", 120))
    need = NEED.get(a.tool)
    history, res = [], {}
    for n in range(1, tries + 1):
        res = check_all(); history.append({k: v[1] for k, v in res.items()})
        down = [v[0] for v in res.values() if not v[1]]
        print(line(res, f"네트워크 점검 {n}/{tries}회:"), flush=True)
        if need is None or res[need][1]: break
        if n < tries:
            print(f"   {res[need][0]} 에 닿지 않아 {wait:.0f}초 뒤 다시 확인합니다({res[need][3]})", flush=True); time.sleep(wait)
    ok = need is None or res[need][1]
    try:
        import cronreport
        cronreport.put("netcheck", tries=len(history), ok=ok, tool=a.tool, hosts={k: {"name": v[0], "ok": v[1], "why": v[3], "sec": round(v[2], 1)} for k, v in res.items()},
                       recovered=[k for k, v in res.items() if v[1] and any(not h.get(k, True) for h in history[:-1])])
    except Exception as ex: print(f"   점검 기록 실패(계속): {ex!r}")
    down = [v[0] for v in res.values() if not v[1]]
    if not ok: print(f"네트워크 점검 실패 — {res[need][0]} 에 {len(history)}번 닿지 못했습니다. 이번 실행은 건너뜁니다.", flush=True); return 1
    if down: print(f"네트워크 주의: {', '.join(down)} 에 닿지 않습니다(이 작업은 계속). 해당 수집은 실패로 기록됩니다.", flush=True)
    if len(history) > 1: print(f"네트워크가 {len(history) - 1}번 기다린 뒤 돌아왔습니다.", flush=True)
    return 0


def summarize(run=None):
    rec = netfail.load(run=run or os.environ.get("YT_RUN"))
    net = [r for r in rec if not netfail.is_http(r["kind"])]
    http = [r for r in rec if netfail.is_http(r["kind"])]
    by = collections.defaultdict(collections.Counter)
    for r in net: by[r["host"]][r["kind"]] += 1
    return net, http, by


def cmd_summary(a):
    net, http, by = summarize()
    if net:
        print(f"네트워크 실패 {len(net)}건 — " + " · ".join(f"{h} {sum(c.values())}건({', '.join(f'{k} {n}' for k, n in c.most_common())})" for h, c in sorted(by.items(), key=lambda kv: -sum(kv[1].values()))), flush=True)
        for r in net[:5]: print(f"   {r['at'][11:]} {r['host']} {r['kind']} — {r['what']}", flush=True)
    else: print("네트워크 실패 0건", flush=True)
    if http: print(f"서버 오류 응답 {len(http)}건 — " + ", ".join(f"{k} {n}" for k, n in collections.Counter(r['kind'] for r in http).most_common(4)), flush=True)
    try:
        import cronreport
        cronreport.put("netfail", total=len(net), http=len(http), hosts={h: dict(c) for h, c in by.items()})
    except Exception: pass
    return 0


if __name__ == "__main__":
    p = argparse.ArgumentParser(); sub = p.add_subparsers(dest="cmd")
    w = sub.add_parser("wait"); w.add_argument("--tool", choices=("claude", "agy"), default="claude"); sub.add_parser("summary")
    a = p.parse_args()
    sys.exit({"wait": cmd_wait, "summary": cmd_summary}.get(a.cmd, cmd_check)(a))
