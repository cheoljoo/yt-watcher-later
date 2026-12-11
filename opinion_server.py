"""의견 저장 서버(로컬 127.0.0.1:8650). nginx 가 /yt_watch_later/api/ 를 여기로 프록시한다.
 POST /action_report {id,on} · /action_report_status {id,text=selected|drop} · /comment {id=페이지,author,text,ai} · /comment_ai {id=댓글} · GET /comments/키 ·
 POST /save {id,text} · /action {id,on} · /action_comment {id,text} · /star {id,on} · /check_star {id=확인항목,on} · /opinion_action {id,on} · /opinion_action_comment {id,text} · /action_done, /opinion_action_done {id,on}
 (POST 는 로그인 쿠키 ytwl_session 필요 — auth.py. 계정: POST /signup · /login · /logout · /session {client})   GET /opinions, /actions, /opinion_actions, /stars, /check_stars -> JSON
 서비스 서버(role.py 가 service)에서는 저장이 성공할 때마다 inbox 에도 한 줄 쌓는다(개발 서버가 가져가 원본 DB 에 반영).
예전 공유 토큰(X-Token, ~/.config/yt-watcher-later/token)은 꺼져 있다 — 환경변수 YTWL_LEGACY_TOKEN=1 로만 다시 켠다.   실행: uv run opinion_server.py"""
import hmac, json, os, pathlib, urllib.parse, uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import auth as A, db as D, opinions as O, comments as C, action_report as AR, checkstar as CS, markers as MK, mytodo as MT, inbox, role

PORT = int(os.environ.get("OPINION_PORT", "8650"))
GETS = {"/opinions": O.all_json, "/actions": O.actions_json, "/opinion_actions": O.opinion_actions_json, "/stars": O.stars_json, "/check_stars": CS.stars_json, "/action_reports": AR.all_json, "/markers": MK.all_json}
# 경로 -> (inbox 이벤트 종류, DB 에 반영하는 함수(con, id, text, on))
POSTS = {
    "/save": ("opinion", lambda c, v, t, on: O.save_mine(c, v, t)),
    "/action": ("action", lambda c, v, t, on: O.set_action(c, v, on, t)),
    "/action_comment": ("action_comment", lambda c, v, t, on: O.save_action_comment(c, v, t)),
    "/action_done": ("action_done", lambda c, v, t, on: O.set_done(c, v, on)),
    "/opinion_action": ("opinion_action", lambda c, v, t, on: O.set_opinion_action(c, v, on)),
    "/opinion_action_comment": ("opinion_action_comment", lambda c, v, t, on: O.save_action_comment(c, v, t, "opinion")),
    "/opinion_action_done": ("opinion_action_done", lambda c, v, t, on: O.set_done(c, v, on, "opinion")),
    "/star": ("star", lambda c, v, t, on: O.set_star(c, v, on)),
    "/check_star": ("check_star", lambda c, v, t, on: CS.set_star(c, v, on)),              # 확인 항목의 중요 별표(v=checks.id)
    "/action_report": ("action_report", lambda c, v, t, on: AR.request(c, v, on)),          # 별도 페이지 생성(LLM) 요청/취소
    "/action_report_status": ("action_report_status", lambda c, v, t, on: AR.set_status(c, v, t or "")),   # selected | drop
    "/comment": ("comment", lambda c, v, t, on: C.add(c, v, ask_ai=on, **json.loads(t))),     # v=페이지 키, t={cid,author,body}, on=AI 응답 요청
    "/comment_ai": ("comment_ai", lambda c, v, t, on: C.request_ai(c, v)),                      # v=댓글 id
    "/marker": ("marker", lambda c, v, t, on: MK.save(c, v, t)),                                 # v=item_key(생성) 또는 빈 문자열(색 변경)
    "/marker_delete": ("marker_delete", lambda c, v, t, on: MK.delete(c, v)),                    # v=marker id
    "/my_todo": ("my_todo", lambda c, v, t, on: MT.apply_action(c, v, t)),                       # v=add|done|reopen|due|edit|delete
}
TOKEN_FILE = pathlib.Path.home() / ".config" / "yt-watcher-later" / "token"
LEGACY_TOKEN = os.environ.get("YTWL_LEGACY_TOKEN") == "1"       # 예전 공유 토큰 인증. 기본 꺼짐(로그인으로 대체)
AUTH_POSTS = ("/signup", "/login", "/logout", "/session", "/google")       # 로그인 없이 부르는 계정 경로(inbox 에는 signup · login 이벤트로 쌓는다)

def token():
    return TOKEN_FILE.read_text(encoding="utf-8").strip()

class H(BaseHTTPRequestHandler):
    def _send(self, code, obj, cookie=None):
        b = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json; charset=utf-8"); self.send_header("Content-Length", str(len(b)))
        if cookie: self.send_header("Set-Cookie", cookie)
        self.send_header("Cache-Control", "no-store"); self.end_headers(); self.wfile.write(b)

    def _secure(self):
        return self.headers.get("X-Forwarded-Proto", "").split(",")[0].strip() == "https"

    def _to_inbox(self, etype, vid, text=None, on=None, ev_id=None, ts=None, extra=None):
        """서비스 서버에서만 inbox 에 쌓는다(분리 전 legacy 에서는 같은 DB 가 원본이라 쌓지 않음)."""
        if role.role() != "service": return
        try: inbox.append(etype, vid, text=text, on=on, ev_id=ev_id, ts=ts, extra=extra)
        except Exception as ex: print("inbox 기록 실패:", ex, flush=True)

    def _auth_post(self, path):
        """계정 경로: 가입 · 로그인 · 로그아웃 · 쿠키 로그인 기록. 가입·로그인 기록은 inbox 로 개발 서버에도 보낸다."""
        try:
            n = int(self.headers.get("Content-Length", "0"))
            if n > 5000: return self._send(413, {"ok": False, "message": "너무 깁니다"})
            d = json.loads(self.rfile.read(n) or b"{}")
        except Exception: return self._send(400, {"ok": False, "message": "요청 형식이 잘못됐습니다"})
        info = A.info_of(self.headers, self.client_address[0], d.get("client"))
        tok, sec = A.parse_cookie(self.headers.get("Cookie")), self._secure()
        if path == "/my_todo" and vid == "ai_request" and not (user and user.get("is_paid")):
            return self._send(403, {"ok": False, "message": "paid 계정에서만 AI 의뢰를 사용할 수 있습니다"})
        con = D.connect()
        try:
            def ship(etype, key, rec): self._to_inbox(etype, key, text=json.dumps(rec, ensure_ascii=False), ts=rec["log"]["ts"])
            if path == "/session":              # 쿠키로 들어온 것도 로그인으로 쌓는다
                u, rec = A.cookie_login(con, info, tok)
                if not u: return self._send(200, {"ok": True, "logged_in": False})
                ship("login", rec["log"]["id"], rec)
                return self._send(200, {"ok": True, "logged_in": True, "email": u["email"], "is_super": bool(u.get("is_super")), "plan": u.get("plan", "unpaid"), "is_paid": bool(u.get("is_paid"))}, cookie=A.cookie_header(tok, sec))      # 쿠키 수명을 다시 늘린다
            if path == "/logout":
                rec = A.logout(con, info, tok)
                if rec: ship("login", rec["log"]["id"], rec)
                return self._send(200, {"ok": True}, cookie=A.clear_cookie_header(sec))
            if path == "/google":               # Google 로그인: ID 토큰을 Google 에 확인한 뒤 그 이메일로 로그인(없으면 가입)
                claims, err = A.verify_google(d.get("credential"))
                if not claims: return self._send(401, {"ok": False, "message": err})
                ok, msg, token_, rec, new = A.google_login(con, info, claims)
                ship("signup" if new else "login", rec["account"]["id"] if new else rec["log"]["id"], rec)
                em = A._norm(claims["email"])
                paid = A.is_paid_email(con, em)
                return self._send(200, {"ok": True, "message": msg, "email": em, "is_super": A.is_super_email(con, em), "plan": "paid" if paid else "unpaid", "is_paid": paid}, cookie=A.cookie_header(token_, sec))
            fn = A.signup if path == "/signup" else A.login
            ok, msg, token_, rec = fn(con, info, d.get("email"), d.get("password"))
            if rec:
                if path == "/signup" and ok: ship("signup", rec["account"]["id"], rec)
                else: ship("login", rec["log"]["id"], rec)
            if not ok: return self._send(401 if path == "/login" else 409, {"ok": False, "message": msg})
            em = A._norm(d.get("email"))
            paid = A.is_paid_email(con, em)
            self._send(200, {"ok": True, "message": msg, "email": em, "is_super": A.is_super_email(con, em), "plan": "paid" if paid else "unpaid", "is_paid": paid}, cookie=A.cookie_header(token_, sec))
        finally: con.close()

    def do_GET(self):
        p = self.path.split("?")[0]
        if p.startswith("/comments/"):          # 페이지 키는 경로로 받는다(앞단 프록시가 ?질의를 버려도 되게)
            con = D.connect()
            try: return self._send(200, C.rows(con, urllib.parse.unquote(p[len("/comments/"):])))
            finally: con.close()
        if p == "/auth_config": return self._send(200, {"google_client_id": A.google_client_id()})
        if p == "/my_todos":                   # 개인 할 일: 로그인한 본인 계정의 항목만 반환
            con = D.connect()
            try:
                user = A.user_of(con, A.parse_cookie(self.headers.get("Cookie")))
                if not user: return self._send(401, {"ok": False, "login_required": True, "message": "로그인이 필요합니다"})
                return self._send(200, MT.list_json(con, user["id"]))
            finally: con.close()
        if p not in GETS: return self._send(404, {"ok": False, "message": "not found"})
        con = D.connect()
        try: self._send(200, GETS[p](con))
        finally: con.close()

    def do_POST(self):
        path = self.path.split("?")[0]
        if path in AUTH_POSTS: return self._auth_post(path)
        if path not in POSTS: return self._send(404, {"ok": False, "message": "not found"})
        con = D.connect()
        try:
            user = A.user_of(con, A.parse_cookie(self.headers.get("Cookie")))
            legacy = LEGACY_TOKEN and TOKEN_FILE.exists() and hmac.compare_digest(self.headers.get("X-Token", ""), token())
        finally: con.close()
        if not user and not legacy: return self._send(401, {"ok": False, "login_required": True, "message": "로그인이 필요합니다"})
        try:
            n = int(self.headers.get("Content-Length", "0"))
            if n > 20000: return self._send(413, {"ok": False, "message": "너무 깁니다"})
            d = json.loads(self.rfile.read(n) or b"{}")
            raw_text = d.get("text")
            vid, text, on = str(d["id"]), (None if raw_text is None else str(raw_text)), bool(d.get("on", True))
            if path == "/comment":                  # 댓글 id 는 여기서 한 번만 만든다(inbox 로 개발 서버까지 같은 id)
                text, on = json.dumps({"cid": uuid.uuid4().hex, "author": str(d.get("author", "")), "body": text or "", "author_id": user["id"] if user else None}, ensure_ascii=False), bool(d.get("ai", False))
            elif path == "/marker":
                payload = json.loads(text or "{}")
                if not payload.get("mid"): payload["mid"] = uuid.uuid4().hex
                payload["uid"] = user["id"] if user else None
                text = json.dumps(payload, ensure_ascii=False)
            elif path == "/my_todo" and vid in ("add", "done"):
                payload = json.loads(text or "{}")
                if vid == "add":
                    if not payload.get("tid"): payload["tid"] = uuid.uuid4().hex
                    if not payload.get("td_code") and user:
                        c2 = D.connect()
                        try: payload["td_code"] = MT._next_code(c2, user["id"])
                        finally: c2.close()
                else:
                    if not payload.get("next_tid"): payload["next_tid"] = uuid.uuid4().hex
                    if not payload.get("next_code") and user:
                        c2 = D.connect()
                        try: payload["next_code"] = MT._next_code(c2, user["id"])
                        finally: c2.close()
                text = json.dumps(payload, ensure_ascii=False)
        except Exception: return self._send(400, {"ok": False, "message": "요청 형식이 잘못됐습니다"})
        if path == "/my_todo" and vid == "ai_request" and not (user and user.get("is_paid")):
            return self._send(403, {"ok": False, "message": "paid 계정에서만 AI 의뢰를 사용할 수 있습니다"})
        con = D.connect()
        try:
            etype, apply = POSTS[path]
            with A.who(user): ok, msg = apply(con, vid, text, on)
            if ok and user:                         # 누가 입력했는지(계정 id·이메일, 접속 정보)를 input_log 에 남기고 inbox 이벤트에도 실어 개발 서버 DB 에도 같게 쌓는다
                ev_id, ts, meta = uuid.uuid4().hex, D.now(), A.info_of(self.headers, self.client_address[0])
                meta = {k: meta[k] for k in ("ip", "forwarded", "ua", "referer")}
                A.log_input(con, ev_id, ts, user, meta, etype, vid)
                self._to_inbox(etype, vid, text=text, on=on, ev_id=ev_id, ts=ts, extra={"user": user, "meta": meta})      # 개발 서버로 보낼 입력(분리 전 legacy 에서는 쌓지 않음 — 이미 같은 DB 가 원본)
            elif ok: self._to_inbox(etype, vid, text=text, on=on)
            if ok and not path.startswith("/comment") and path != "/check_star":     # 댓글·확인 항목 별표는 페이지가 열릴 때 API 로 읽으므로 다시 만들 것이 없다
                try:                       # 해당 페이지 즉시 갱신
                    if path in ("/marker", "/marker_delete"): MK.build(con)
                    else:
                        if path == "/save": O.build(con)
                        if path == "/action_report_status": AR.build(con)      # 목록·보고서의 배지와 버튼
                        if path == "/star":
                            import highlight; highlight.build(con)
                        else:                  # 액션 페이지는 의견 내용도 보여 주므로 의견 저장 때도 다시 만든다
                            import actions; actions.build(con)
                except Exception as ex: print("페이지 갱신 실패:", ex, flush=True)
        finally: con.close()
        res = {"ok": ok, "message": msg}
        if ok and path == "/marker": res["id"] = payload["mid"]
        if ok and user: res["who"] = user["email"]
        self._send(200 if ok else 409, res)

    def log_message(self, *a): pass

if __name__ == "__main__":
    print(f"의견 저장 서버 127.0.0.1:{PORT}", flush=True)
    ThreadingHTTPServer(("127.0.0.1", PORT), H).serve_forever()
