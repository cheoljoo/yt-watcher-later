"""네트워크 실패 기록 — 못 받은 것을 조용히 넘기지 않고 data/_net/fail-<날짜>.jsonl 에 한 줄씩 남긴다(표준 라이브러리만).

여러 프로세스(수집·AI 세션이 부르는 work.py 등)가 각자 쓰므로 파일에 덧붙이기만 한다. 실행 끝에 netcheck.py summary 가 모아서 로그·메일에 적는다.
기록하다 실패해도 호출한 쪽에는 영향이 없다."""
import datetime, json, os, pathlib, socket, ssl, urllib.error, urllib.parse

DIR = pathlib.Path(os.environ.get("YT_NET_DIR", pathlib.Path(__file__).resolve().parent / "data" / "_net"))


def classify(ex):
    """예외 → 짧은 분류. 네트워크 자체 문제는 'DNS'·'시간 초과'·'연결 거부'·'연결 끊김'·'TLS', 서버가 답한 오류는 'HTTP 번호'."""
    if isinstance(ex, urllib.error.HTTPError): return f"HTTP {ex.code}"
    reason = getattr(ex, "reason", None) if isinstance(ex, urllib.error.URLError) else None
    for e in (reason, ex):
        if isinstance(e, socket.gaierror): return "DNS"
        if isinstance(e, (socket.timeout, TimeoutError)): return "시간 초과"
        if isinstance(e, ConnectionRefusedError): return "연결 거부"
        if isinstance(e, (ConnectionResetError, ConnectionAbortedError, BrokenPipeError)): return "연결 끊김"
        if isinstance(e, ssl.SSLError): return "TLS"
    text = str(ex).lower()
    if any(k in text for k in ("name resolution", "name or service", "getaddrinfo", "nodename nor servname")): return "DNS"
    if "timed out" in text or "timeout" in text: return "시간 초과"
    if "connection refused" in text: return "연결 거부"
    if "unreachable" in text: return "연결 불가"
    return type(ex).__name__


def is_http(kind): return kind.startswith("HTTP ")


def host_of(url):
    try: return urllib.parse.urlsplit(url).hostname or str(url)[:60]
    except Exception: return str(url)[:60]


def record(url, ex, what=""):
    """못 받은 일 하나를 남긴다. url 은 주소(또는 이름), what 은 무엇을 받으려 했는지."""
    try:
        DIR.mkdir(parents=True, exist_ok=True)
        line = json.dumps({"at": datetime.datetime.now().isoformat(timespec="seconds"), "run": os.environ.get("YT_RUN") or "manual", "host": host_of(url),
                           "kind": classify(ex), "what": str(what)[:80], "err": str(ex)[:160]}, ensure_ascii=False)
        with open(DIR / f"fail-{datetime.date.today().isoformat()}.jsonl", "a", encoding="utf-8") as f: f.write(line + "\n")
    except Exception: pass


def load(run=None, day=None):
    """이 실행(run) 또는 그날(day)의 기록."""
    out = []
    day = day or datetime.date.today().isoformat()
    for p in sorted(DIR.glob("fail-*.jsonl")):
        if not run and day not in p.name: continue
        for ln in p.read_text(encoding="utf-8").split("\n"):
            try: r = json.loads(ln)
            except ValueError: continue
            if not run or r.get("run") == run: out.append(r)
    return out
