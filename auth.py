"""웹 입력용 로그인(이메일 + 비밀번호). 예전 공유 토큰(X-Token)을 대신한다.

- 계정: 이메일(소문자로 저장) + 비밀번호(scrypt 해시). 없으면 '계정 만들기', 있으면 '로그인'.
- 쿠키 `ytwl_session`: 로그인하면 브라우저에 넣어 두고 계속 쓴다(만료 없음 — 브라우저 상한 400일을 요청마다 다시 늘려 사실상 계속).
  DB(sessions)에는 쿠키 값의 sha256 해시만 둔다.
- 기록(지우지 않고 쌓기만): accounts(가입 때 IP·브라우저·언어·시간대 등), login_log(가입·비밀번호 로그인·쿠키 로그인·실패·로그아웃 전부),
  input_log(어느 계정이 어떤 입력을 했는가).
- 서비스 서버에서 생긴 기록은 inbox 이벤트(signup · login)로 개발 서버에 전해져 같은 id 로 반영된다(INSERT OR IGNORE 라 두 번 와도 중복 없음).
- 이 파일은 db·표준 라이브러리만 쓴다(여러 페이지에 들어가는 로그인 창 JS 문자열 `JS` 도 여기에 있다)."""
import contextlib, contextvars, hashlib, hmac, json, re, secrets, time, urllib.parse, urllib.request, uuid
import db as D

_WHO = contextvars.ContextVar("input_who", default=None)


@contextlib.contextmanager
def who(user):
    """이 블록 안의 DB 저장이 어느 로그인 계정(user={'id','email'})의 입력인지 지정한다."""
    t = _WHO.set(user if isinstance(user, dict) and user.get("id") else None)
    try: yield
    finally: _WHO.reset(t)


def current_uid():
    u = _WHO.get()
    return str(u["id"]) if u and u.get("id") else None


def all_emails(con):
    """가입된 모든 계정 이메일 목록."""
    return [r[0] for r in con.execute("SELECT email FROM accounts WHERE email IS NOT NULL AND email!='' ORDER BY created_at, email")]


def who_options(con, extras=()):
    """필터 드롭다운용 [(값, 라벨)] 목록: 가입 계정 전체 + 항목에 실제 존재하는 값(중복 제거)."""
    vals = []
    seen = set()
    for v in list(all_emails(con)) + list(extras):
        s = str(v or "").strip()
        if s and s not in seen:
            seen.add(s)
            vals.append((s, s))
    return vals


def who_of_videos(con):
    """video_id -> 이 영상에 웹 입력(의견·액션·별표·보고서·형광펜·댓글)을 남긴 이메일 집합."""
    out = {}
    def add(vid, em):
        if vid and em: out.setdefault(str(vid), set()).add(str(em))
    for tbl in ("opinions", "actions", "opinion_actions", "stars", "action_reports"):
        for r in con.execute(f"SELECT t.video_id, a.email FROM {tbl} t JOIN accounts a ON a.id=t.account_id"):
            add(r[0], r[1])
    for r in con.execute("SELECT m.item_key, a.email FROM text_markers m JOIN accounts a ON a.id=m.account_id WHERE m.item_key LIKE 'video:%' OR m.item_key LIKE 'opinion:%'"):
        add(str(r[0]).split(":", 1)[1], r[1])
    for r in con.execute("SELECT c.page, a.email FROM page_comments c JOIN accounts a ON a.id=c.author_id WHERE c.page LIKE 'ar_%'"):
        add(str(r[0])[3:], r[1])
    for r in con.execute("SELECT vid, email FROM input_log WHERE email IS NOT NULL AND type!='check_star' AND type!='marker'"):
        add(r[0], r[1])
    return out


def who_of_checks(con):
    """check_id(str) -> 이 확인 항목에 중요 별표·형광펜을 남긴 이메일 집합."""
    out = {}
    def add(cid, em):
        if cid and em: out.setdefault(str(cid), set()).add(str(em))
    for r in con.execute("SELECT s.check_id, a.email FROM check_stars s JOIN accounts a ON a.id=s.account_id"):
        add(r[0], r[1])
    for r in con.execute("SELECT m.item_key, a.email FROM text_markers m JOIN accounts a ON a.id=m.account_id WHERE m.item_key LIKE 'check:%'"):
        add(str(r[0]).split(":", 1)[1], r[1])
    for r in con.execute("SELECT vid, email FROM input_log WHERE email IS NOT NULL AND type='check_star'"):
        add(r[0], r[1])
    return out

COOKIE = "ytwl_session"
COOKIE_AGE = 400 * 24 * 3600           # 브라우저가 허용하는 최대(약 400일). 요청마다 다시 보내 늘린다
SUPER_EMAILS = {"cheoljoo@gmail.com"}  # 가입 시 자동으로 super user(모든 Who 필터 보기) 권한을 주는 기본 이메일
PAID_EMAILS = {"cheoljoo@gmail.com"}   # 가입 시 자동으로 paid 등급(AI 의뢰 가능) 을 주는 기본 이메일
EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+'\-]+@[A-Za-z0-9\-]+(\.[A-Za-z0-9\-]+)*\.[A-Za-z]{2,}$")
MIN_PW, MAX_PW = 8, 200
KEEP_HEADERS = ("User-Agent", "Accept-Language", "Accept-Encoding", "Referer", "Origin", "Host", "X-Forwarded-For", "X-Forwarded-Proto",
                "X-Real-IP", "Sec-CH-UA", "Sec-CH-UA-Platform", "Sec-CH-UA-Mobile", "Sec-Fetch-Site", "DNT")
_FAILS = {}                              # 로그인 실패 제한(프로세스 메모리): 키 -> 최근 실패 시각들
FAIL_MAX, FAIL_WINDOW = 8, 600


def hash_pw(pw):
    salt = secrets.token_bytes(16)
    dk = hashlib.scrypt(pw.encode(), salt=salt, n=2 ** 14, r=8, p=1, dklen=32)
    return f"scrypt$14$8$1${salt.hex()}${dk.hex()}"


def verify_pw(pw, stored):
    try:
        _, n, r, p, salt, dk = stored.split("$")
        got = hashlib.scrypt(pw.encode(), salt=bytes.fromhex(salt), n=2 ** int(n), r=int(r), p=int(p), dklen=len(dk) // 2)
        return hmac.compare_digest(got.hex(), dk)
    except Exception:
        return False


def _hash_token(t): return hashlib.sha256(t.encode()).hexdigest()
def _norm(email): return str(email or "").strip().lower()


def info_of(headers, remote, client=None):
    """요청 한 건의 접속 정보: IP(프록시가 알려 준 실제 주소 우선)·브라우저·언어·참조 페이지·헤더 일부, 브라우저가 알려 준 시간대·화면 등."""
    h = lambda k: str(headers.get(k, "") or "")
    xff, real = h("X-Forwarded-For"), h("X-Real-IP")
    cl = client if isinstance(client, dict) else {}
    cl = {str(k)[:30]: str(v)[:200] for k, v in list(cl.items())[:20]}
    return {"ip": real or (xff.split(",")[0].strip() if xff else "") or str(remote), "remote": str(remote), "forwarded": xff[:300],
            "ua": h("User-Agent")[:500], "lang": h("Accept-Language")[:200], "referer": h("Referer")[:300], "origin": h("Origin")[:200], "host": h("Host")[:200],
            "headers": {k: h(k)[:300] for k in KEEP_HEADERS if h(k)}, "client": cl}


def parse_cookie(header):
    for part in str(header or "").split(";"):
        k, _, v = part.strip().partition("=")
        if k == COOKIE and v: return v
    return ""


def cookie_header(token, secure=False):
    return f"{COOKIE}={token}; Max-Age={COOKIE_AGE}; Path=/; HttpOnly; SameSite=Lax" + ("; Secure" if secure else "")


def clear_cookie_header(secure=False):
    return f"{COOKIE}=; Max-Age=0; Path=/; HttpOnly; SameSite=Lax" + ("; Secure" if secure else "")


def _log_row(info, account_id, email, method, ok, reason="", ts=None):
    return {"id": uuid.uuid4().hex, "ts": ts or D.now(), "account_id": account_id, "email": email, "method": method, "ok": int(bool(ok)), "reason": reason,
            "ip": info["ip"], "forwarded": info["forwarded"], "ua": info["ua"], "lang": info["lang"], "referer": info["referer"], "origin": info["origin"], "host": info["host"],
            "info": json.dumps({"remote": info["remote"], "headers": info["headers"], "client": info["client"]}, ensure_ascii=False)}


# ── 기록 반영(서비스 서버 요청 처리와 개발 서버 inbox 반영이 같은 함수를 쓴다) ──
def apply_signup(con, rec):
    a, s, lg = dict(rec["account"]), rec.get("session"), rec.get("log")
    a.setdefault("provider", "password"); a.setdefault("google_sub", None)
    a.setdefault("is_super", 1 if _norm(a.get("email")) in SUPER_EMAILS else 0)
    a.setdefault("plan", "paid" if _norm(a.get("email")) in PAID_EMAILS else "unpaid")
    con.execute("""INSERT OR IGNORE INTO accounts(id,email,pw_hash,created_at,signup_ip,signup_forwarded,signup_ua,signup_lang,signup_referer,signup_origin,signup_host,signup_info,provider,google_sub,is_super,plan)
                   VALUES(:id,:email,:pw_hash,:created_at,:signup_ip,:signup_forwarded,:signup_ua,:signup_lang,:signup_referer,:signup_origin,:signup_host,:signup_info,:provider,:google_sub,:is_super,:plan)""", a)
    apply_login(con, {"session": s, "log": lg})
    return True, "계정을 반영했습니다"


def apply_login(con, rec):
    s, lg = rec.get("session"), rec.get("log")
    if s:
        con.execute("INSERT OR IGNORE INTO sessions(token_hash,account_id,created_at,ip,ua,last_seen,last_ip,login_count) VALUES(:token_hash,:account_id,:created_at,:ip,:ua,:created_at,:ip,1)", s)
    if rec.get("touch"):
        t = rec["touch"]
        con.execute("UPDATE sessions SET last_seen=?, last_ip=?, login_count=login_count+1 WHERE token_hash=? AND (last_seen IS NULL OR last_seen<=?)", (t["ts"], t["ip"], t["token_hash"], t["ts"]))
    if rec.get("drop"): con.execute("DELETE FROM sessions WHERE token_hash=?", (rec["drop"],))
    if lg:
        con.execute("""INSERT OR IGNORE INTO login_log(id,ts,account_id,email,method,ok,reason,ip,forwarded,ua,lang,referer,origin,host,info)
                       VALUES(:id,:ts,:account_id,:email,:method,:ok,:reason,:ip,:forwarded,:ua,:lang,:referer,:origin,:host,:info)""", lg)
    con.commit()
    return True, "로그인 기록을 반영했습니다"


def log_input(con, ev_id, ts, user, info, type_, vid):
    """어느 계정이 한 입력인지 한 줄 남긴다. 같은 이벤트 id 는 한 번만."""
    if not user: return
    con.execute("INSERT OR IGNORE INTO input_log(id,ts,account_id,email,type,vid,ip,forwarded,ua,referer) VALUES(?,?,?,?,?,?,?,?,?,?)",
                (ev_id, ts, user.get("id"), user.get("email"), type_, str(vid)[:200], info.get("ip"), info.get("forwarded"), info.get("ua"), info.get("referer")))
    con.commit()


# ── 요청 처리 ──
def _throttled(keys):
    now = time.time()
    for k in keys:
        _FAILS[k] = [t for t in _FAILS.get(k, []) if now - t < FAIL_WINDOW]
    return any(len(_FAILS[k]) >= FAIL_MAX for k in keys)


def _fail(keys):
    for k in keys: _FAILS.setdefault(k, []).append(time.time())


def signup(con, info, email, pw):
    """반환 (ok, 메시지, 쿠키 토큰, inbox 에 보낼 기록)."""
    email = _norm(email)
    if len(email) > 254 or not EMAIL_RE.match(email): return False, "이메일 형식이 올바르지 않습니다 (예: name@example.com)", None, None
    if not (MIN_PW <= len(str(pw or "")) <= MAX_PW): return False, f"비밀번호는 {MIN_PW}자 이상이어야 합니다", None, None
    if _throttled([f"s:{info['ip']}"]): return False, "시도가 너무 많습니다. 잠시 뒤에 다시 해 주세요", None, None
    _fail([f"s:{info['ip']}"])           # 가입은 IP 당 10분에 8번까지(성공도 센다)
    if con.execute("SELECT 1 FROM accounts WHERE email=?", (email,)).fetchone(): return False, "이미 가입된 이메일입니다. 로그인해 주세요", None, None
    ts, aid, token = D.now(), uuid.uuid4().hex, secrets.token_urlsafe(32)
    acct = {"id": aid, "email": email, "pw_hash": hash_pw(pw), "created_at": ts, "signup_ip": info["ip"], "signup_forwarded": info["forwarded"], "signup_ua": info["ua"],
            "signup_lang": info["lang"], "signup_referer": info["referer"], "signup_origin": info["origin"], "signup_host": info["host"],
            "signup_info": json.dumps({"remote": info["remote"], "headers": info["headers"], "client": info["client"]}, ensure_ascii=False)}
    rec = {"account": acct, "session": {"token_hash": _hash_token(token), "account_id": aid, "created_at": ts, "ip": info["ip"], "ua": info["ua"]},
           "log": _log_row(info, aid, email, "signup", True, "계정 만들기", ts)}
    apply_signup(con, rec)
    return True, "계정을 만들고 로그인했습니다", token, rec


def login(con, info, email, pw):
    email = _norm(email)
    keys = [f"l:{info['ip']}", f"e:{email}"]
    if _throttled(keys):
        return False, "실패가 너무 많습니다. 10분 뒤에 다시 해 주세요", None, None
    row = con.execute("SELECT id, pw_hash FROM accounts WHERE email=?", (email,)).fetchone()
    ok = verify_pw(str(pw or ""), row["pw_hash"] if row else hash_pw("x" * 12))      # 없는 계정도 같은 시간이 걸리게
    if not (row and ok):
        _fail(keys)
        rec = {"log": _log_row(info, row["id"] if row else None, email, "password", False, "이메일 또는 비밀번호 불일치")}
        apply_login(con, rec)
        return False, "이메일 또는 비밀번호가 맞지 않습니다", None, rec
    ts, token = D.now(), secrets.token_urlsafe(32)
    rec = {"session": {"token_hash": _hash_token(token), "account_id": row["id"], "created_at": ts, "ip": info["ip"], "ua": info["ua"]},
           "log": _log_row(info, row["id"], email, "password", True, "", ts)}
    apply_login(con, rec)
    return True, "로그인했습니다", token, rec


def google_client_id():
    """Google 로그인용 OAuth 클라이언트 ID(공개 값). ~/.config/yt-watcher-later/env 또는 .env 의 GOOGLE_CLIENT_ID. 없으면 Google 버튼을 숨긴다."""
    try:
        import marketdata as M
        return (M.secret("GOOGLE_CLIENT_ID") or "").strip()
    except Exception:
        return ""


def verify_google(credential):
    """Google 이 발급한 ID 토큰을 Google 의 tokeninfo 로 확인한다(서명·만료는 Google 이 검사). 반환 (claims 또는 None, 오류 메시지)."""
    cid = google_client_id()
    if not cid: return None, "Google 로그인이 설정되어 있지 않습니다"
    if not credential or len(str(credential)) > 4000: return None, "Google 응답이 올바르지 않습니다"
    try:
        url = "https://oauth2.googleapis.com/tokeninfo?" + urllib.parse.urlencode({"id_token": credential})
        with urllib.request.urlopen(url, timeout=10) as r: c = json.loads(r.read())
    except Exception:
        return None, "Google 확인에 실패했습니다(토큰이 잘못됐거나 서버가 Google 에 연결하지 못함)"
    if c.get("aud") != cid or c.get("iss") not in ("accounts.google.com", "https://accounts.google.com"): return None, "이 사이트용 Google 토큰이 아닙니다"
    if str(c.get("email_verified")).lower() != "true" or not c.get("email"): return None, "확인된 Google 이메일이 아닙니다"
    if int(c.get("exp", 0)) < time.time(): return None, "Google 토큰이 만료됐습니다. 다시 눌러 주세요"
    return c, ""


def google_login(con, info, claims):
    """Google 로 확인된 이메일로 로그인(계정이 없으면 만든다). 반환 (ok, 메시지, 쿠키 토큰, inbox 기록, 새 계정 여부)."""
    email, ts, token = _norm(claims["email"]), D.now(), secrets.token_urlsafe(32)
    row = con.execute("SELECT id FROM accounts WHERE email=?", (email,)).fetchone()
    sess = lambda aid: {"token_hash": _hash_token(token), "account_id": aid, "created_at": ts, "ip": info["ip"], "ua": info["ua"]}
    if row:
        rec = {"session": sess(row["id"]), "log": _log_row(info, row["id"], email, "google", True, "", ts)}
        apply_login(con, rec)
        return True, "Google 로 로그인했습니다", token, rec, False
    aid = uuid.uuid4().hex
    acct = {"id": aid, "email": email, "pw_hash": "", "created_at": ts, "signup_ip": info["ip"], "signup_forwarded": info["forwarded"], "signup_ua": info["ua"],
            "signup_lang": info["lang"], "signup_referer": info["referer"], "signup_origin": info["origin"], "signup_host": info["host"],
            "signup_info": json.dumps({"remote": info["remote"], "headers": info["headers"], "client": info["client"], "google_name": claims.get("name")}, ensure_ascii=False),
            "provider": "google", "google_sub": str(claims.get("sub") or "")}
    rec = {"account": acct, "session": sess(aid), "log": _log_row(info, aid, email, "signup", True, "Google 로 계정 만들기", ts)}
    apply_signup(con, rec)
    return True, "Google 계정으로 가입하고 로그인했습니다", token, rec, True


def is_super_email(con, email):
    r = con.execute("SELECT is_super FROM accounts WHERE email=?", (_norm(email),)).fetchone()
    return bool(r and r["is_super"])


def set_super(con, email, on=True):
    """계정의 super user 권한을 켜거나 끈다(추후 super user 추가·해제용). 반환 (ok, 메시지)."""
    em = _norm(email)
    cur = con.execute("UPDATE accounts SET is_super=? WHERE email=?", (1 if on else 0, em))
    con.commit()
    if not cur.rowcount: return False, f"가입된 계정이 없습니다: {em}"
    return True, f"{em} -> super={'ON' if on else 'OFF'}"


def is_paid_email(con, email):
    r = con.execute("SELECT plan FROM accounts WHERE email=?", (_norm(email),)).fetchone()
    return bool(r and r["plan"] == "paid")


def set_plan(con, email, plan):
    """계정 등급(paid|unpaid)을 바꾼다. 반환 (ok, 메시지)."""
    if plan not in ("paid", "unpaid"): return False, "paid 또는 unpaid 만 지정할 수 있습니다"
    em = _norm(email)
    cur = con.execute("UPDATE accounts SET plan=? WHERE email=?", (plan, em))
    con.commit()
    if not cur.rowcount: return False, f"가입된 계정이 없습니다: {em}"
    return True, f"{em} -> plan={plan}"


def user_of(con, token):
    """쿠키 값 → {"id","email","is_super","plan","is_paid"} 또는 None."""
    if not token: return None
    r = con.execute("SELECT a.id, a.email, COALESCE(a.is_super, 0) AS is_super, COALESCE(a.plan, 'unpaid') AS plan FROM sessions s JOIN accounts a ON a.id=s.account_id WHERE s.token_hash=?", (_hash_token(token),)).fetchone()
    return {"id": r["id"], "email": r["email"], "is_super": bool(r["is_super"]), "plan": r["plan"], "is_paid": r["plan"] == "paid"} if r else None


def cookie_login(con, info, token):
    """쿠키로 들어온 것도 로그인으로 기록한다. 반환 (사용자 또는 None, inbox 에 보낼 기록 또는 None)."""
    u = user_of(con, token)
    if not u: return None, None
    ts = D.now()
    rec = {"touch": {"token_hash": _hash_token(token), "ts": ts, "ip": info["ip"]}, "log": _log_row(info, u["id"], u["email"], "cookie", True, "", ts)}
    apply_login(con, rec)
    return u, rec


def logout(con, info, token):
    u = user_of(con, token)
    if not u: return None
    rec = {"drop": _hash_token(token), "log": _log_row(info, u["id"], u["email"], "logout", True)}
    apply_login(con, rec)
    return rec


# ── 브라우저: 로그인 창 + 쓰기 요청 도우미 (여러 페이지의 JS 가 같은 것을 쓴다. 한 페이지에 여러 번 들어가도 한 번만 동작) ──
JS = r"""<script>(function(){
if(window.ytwlFetch)return;
var API=location.pathname.indexOf('/action_reports/')>=0?'../api/':'api/',me=null,isSuper=false,isPaid=false,chip=null,dlg=null,gid=null;
function cfg(){if(gid!==null)return Promise.resolve(gid);return fetch(API+'auth_config').then(function(r){return r.ok?r.json():{}}).then(function(j){gid=j.google_client_id||'';return gid}).catch(function(){return ''})}
function loadG(cb){if(window.google&&google.accounts&&google.accounts.id)return cb();var s=document.createElement('script');s.src='https://accounts.google.com/gsi/client';s.async=true;s.onload=cb;document.head.appendChild(s)}
function client(){var n=navigator,o={};try{o.tz=Intl.DateTimeFormat().resolvedOptions().timeZone}catch(x){}
 o.screen=(screen.width||0)+'x'+(screen.height||0)+'@'+(window.devicePixelRatio||1);o.lang=n.language||'';o.langs=(n.languages||[]).join(',');
 o.platform=(n.userAgentData&&n.userAgentData.platform)||n.platform||'';o.touch=n.maxTouchPoints||0;o.page=location.pathname+location.hash;return o}
function post(url,body){return fetch(url,{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}).then(function(r){return r.json().then(function(j){return[r.status,j]})})}
function syncWho(reset){
 [].slice.call(document.querySelectorAll('#f-who,#st-who,#if-w,select[data-k="who"]')).forEach(function(s){
  if(reset||!s._allOpts){s._allOpts=[].slice.call(s.options).map(function(o){return{v:o.value,t:o.textContent,l:o.getAttribute('data-l')||''}})}
  var cur=s.value,keep=s._allOpts.filter(function(o){if(o.v==='all')return true;if(!me)return false;return isSuper||o.v===me});
  s.textContent='';keep.forEach(function(o){var op=document.createElement('option');op.value=o.v;op.textContent=o.t;if(o.l)op.setAttribute('data-l',o.l);s.appendChild(op)});
  if(keep.some(function(o){return o.v===cur}))s.value=cur;
  else{s.value='all';if(s.onchange)s.onchange()}
 });
}
window.ytwlSyncWho=syncWho;
function paint(){var m=document.querySelector('main');if(m)m.style.visibility=me?'visible':'hidden';
 var top=document.getElementById('ytwl-top-id');if(top){top.textContent=me?('👤 '+me+(isSuper?' ★':'')+(isPaid?'':' (무료)')):'🔑 로그인';top.style.cursor='pointer';top.title=me?'누르면 로그아웃합니다':'누르면 로그인합니다';top.onclick=function(){if(me){post(API+'logout',{}).then(function(){me=null;isSuper=false;isPaid=false;paint();open()})}else open()}}
 if(!chip)return;chip.textContent=me?('👤 '+me+(isSuper?' ★':'')+(isPaid?'':' (무료)')+' · 로그아웃'):'🔑 로그인';chip.title=me?'누르면 이 브라우저에서 로그아웃합니다':'입력(저장)하려면 로그인하세요';syncWho();
 try{document.dispatchEvent(new CustomEvent('ytwl-auth',{detail:{email:me,is_super:isSuper,is_paid:isPaid}}))}catch(x){}}
function mk(t,c,x){var e=document.createElement(t);if(c)e.className=c;if(x)e.textContent=x;return e}
function open(){return new Promise(function(done){
 if(dlg)dlg.remove();var mode='login';
 var bg=mk('div'),box=mk('div'),h=mk('b','','🔑 로그인이 필요합니다'),tabs=mk('div'),tl=mk('button','','로그인'),ts=mk('button','','계정 만들기'),
  em=mk('input'),pw=mk('input'),pw2=mk('input'),msg=mk('div'),ok=mk('button','','로그인'),row=mk('div'),gb=mk('div'),sep=mk('div','','또는 이메일로');
 bg.style.cssText='position:fixed;inset:0;background:var(--bg,#18181b);z-index:100000;display:flex;align-items:center;justify-content:center';
 box.style.cssText='background:#fff;color:#222;border-radius:10px;padding:16px 18px;width:min(92vw,340px);box-shadow:0 8px 30px rgba(0,0,0,.35);font:14px/1.5 sans-serif';
 [em,pw,pw2].forEach(function(i){i.style.cssText='display:block;width:100%;box-sizing:border-box;margin:6px 0;padding:7px;font-size:14px'});
 em.type='email';em.placeholder='이메일 (예: name@example.com)';em.autocomplete='username';pw.type='password';pw.placeholder='비밀번호 (8자 이상)';pw2.type='password';pw2.placeholder='비밀번호 한 번 더';pw2.style.display='none';
 msg.style.cssText='min-height:1.4em;color:#c92a2a;font-size:13px';row.style.cssText='display:flex;gap:8px;justify-content:flex-end;margin-top:8px';tabs.style.cssText='margin:8px 0';
 function setMode(m){mode=m;tl.style.fontWeight=m=='login'?'700':'400';ts.style.fontWeight=m=='signup'?'700':'400';pw2.style.display=m=='signup'?'block':'none';ok.textContent=m=='login'?'로그인':'계정 만들기';pw.autocomplete=m=='login'?'current-password':'new-password';msg.textContent=''}
 tl.onclick=function(){setMode('login')};ts.onclick=function(){setMode('signup')};tl.type=ts.type=ok.type='button';
 gb.style.cssText='display:flex;justify-content:center;margin:10px 0 2px;min-height:0';sep.style.cssText='display:none;text-align:center;color:#888;font-size:12px;margin:4px 0';
 function close(r){bg.remove();dlg=null;done(r)}
 function fin(r){ok.disabled=false;if(r[1].ok){me=r[1].email;isSuper=!!r[1].is_super;isPaid=!!r[1].is_paid;paint();close(true)}else{msg.style.color='#c92a2a';msg.textContent=r[1].message||'실패했습니다'}}
 cfg().then(function(id){if(!id)return;loadG(function(){try{google.accounts.id.initialize({client_id:id,callback:function(c){msg.style.color='#555';msg.textContent='Google 확인 중…';post(API+'google',{credential:c.credential,client:client()}).then(fin).catch(function(){msg.style.color='#c92a2a';msg.textContent='서버에 연결하지 못했습니다'})}});
  google.accounts.id.renderButton(gb,{theme:'outline',size:'large',text:'continue_with',width:280,locale:'ko'});sep.style.display='block'}catch(x){}})});
 ok.onclick=function(){var e=em.value.trim(),p=pw.value;if(!e||!p){msg.textContent='이메일과 비밀번호를 입력하세요';return}
  if(mode=='signup'&&p!==pw2.value){msg.textContent='비밀번호 두 개가 다릅니다';return}
  ok.disabled=true;msg.style.color='#555';msg.textContent='확인 중…';
  post(API+mode,{email:e,password:p,client:client()}).then(fin).catch(function(){ok.disabled=false;msg.style.color='#c92a2a';msg.textContent='서버에 연결하지 못했습니다'})};
 [em,pw,pw2].forEach(function(i){i.addEventListener('keydown',function(ev){if(ev.key==='Enter')ok.click()})});
 tabs.appendChild(tl);tabs.appendChild(ts);row.appendChild(ok);[h,gb,sep,tabs,em,pw,pw2,msg,row].forEach(function(n){box.appendChild(n)});bg.appendChild(box);document.body.appendChild(bg);dlg=bg;setMode('login');em.focus()})}
window.ytwlFetch=function(url,body,again){return post(url,body).then(function(p){
 if(p[0]==401&&!again)return open().then(function(ok){return ok?window.ytwlFetch(url,body,true):[401,{ok:false,message:'로그인이 필요합니다'}]});return p})};
function boot(){chip=mk('button','','');chip.type='button';chip.style.cssText='position:fixed;left:8px;bottom:8px;z-index:99999;font-size:12px;padding:3px 8px;opacity:.7;border-radius:12px;border:1px solid #8885;background:#fffc;color:#333;cursor:pointer';
 chip.onclick=function(){if(me){post(API+'logout',{}).then(function(){me=null;isSuper=false;isPaid=false;paint();open()})}else open()};document.body.appendChild(chip);paint();
 post(API+'session',{client:client()}).then(function(r){if(r[1]&&r[1].logged_in){me=r[1].email;isSuper=!!r[1].is_super;isPaid=!!r[1].is_paid;paint()}
  else open()}).catch(function(){open()})}      // 비로그인 시 닫기 없이 반드시 로그인/가입 창을 띄운다
if(document.body)boot();else document.addEventListener('DOMContentLoaded',boot);
})();</script>"""


if __name__ == "__main__":
    import sys
    a = sys.argv[1:]
    con = D.connect()
    try:
        if len(a) >= 2 and a[0] in ("super", "unsuper"):
            ok, msg = set_super(con, a[1], a[0] == "super")
            print(msg); sys.exit(0 if ok else 1)
        if len(a) >= 2 and a[0] in ("paid", "unpaid"):
            ok, msg = set_plan(con, a[1], a[0])
            print(msg); sys.exit(0 if ok else 1)
        for r in con.execute("SELECT email, COALESCE(is_super,0) AS s, COALESCE(plan,'unpaid') AS p, provider, created_at FROM accounts ORDER BY created_at"):
            print(f"{r['email']}\tsuper={r['s']}\tplan={r['p']}\t{r['provider'] or 'password'}\t{r['created_at']}")
    finally:
        con.close()
