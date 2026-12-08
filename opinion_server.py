"""의견 저장 서버(로컬 127.0.0.1:8650). nginx 가 /yt_watch_later/api/ 를 여기로 프록시한다.
 POST /action_report {id,on} · /action_report_status {id,text=selected|drop} · /comment {id=페이지,author,text,ai} · /comment_ai {id=댓글} · GET /comments/키 ·
 POST /save {id,text} · /action {id,on} · /action_comment {id,text} · /star {id,on} · /check_star {id=확인항목,on} · /opinion_action {id,on} · /opinion_action_comment {id,text} · /action_done, /opinion_action_done {id,on}
 (POST 는 헤더 X-Token 필요)   GET /opinions, /actions, /opinion_actions, /stars, /check_stars -> JSON
 서비스 서버(role.py 가 service)에서는 저장이 성공할 때마다 inbox 에도 한 줄 쌓는다(개발 서버가 가져가 원본 DB 에 반영).
토큰: ~/.config/yt-watcher-later/token (프로젝트 밖, git 에 올리지 않음).   실행: uv run opinion_server.py"""
import hmac, json, os, pathlib, urllib.parse, uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import db as D, opinions as O, comments as C, action_report as AR, checkstar as CS, markers as MK, inbox, role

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
}
TOKEN_FILE = pathlib.Path.home() / ".config" / "yt-watcher-later" / "token"

def token():
    return TOKEN_FILE.read_text(encoding="utf-8").strip()

class H(BaseHTTPRequestHandler):
    def _send(self, code, obj):
        b = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json; charset=utf-8"); self.send_header("Content-Length", str(len(b)))
        self.send_header("Cache-Control", "no-store"); self.end_headers(); self.wfile.write(b)

    def do_GET(self):
        p = self.path.split("?")[0]
        if p.startswith("/comments/"):          # 페이지 키는 경로로 받는다(앞단 프록시가 ?질의를 버려도 되게)
            con = D.connect()
            try: return self._send(200, C.rows(con, urllib.parse.unquote(p[len("/comments/"):])))
            finally: con.close()
        if p not in GETS: return self._send(404, {"ok": False, "message": "not found"})
        con = D.connect()
        try: self._send(200, GETS[p](con))
        finally: con.close()

    def do_POST(self):
        path = self.path.split("?")[0]
        if path not in POSTS: return self._send(404, {"ok": False, "message": "not found"})
        if not hmac.compare_digest(self.headers.get("X-Token", ""), token()): return self._send(401, {"ok": False, "message": "토큰이 맞지 않습니다"})
        try:
            n = int(self.headers.get("Content-Length", "0"))
            if n > 20000: return self._send(413, {"ok": False, "message": "너무 깁니다"})
            d = json.loads(self.rfile.read(n) or b"{}")
            raw_text = d.get("text")
            vid, text, on = str(d["id"]), (None if raw_text is None else str(raw_text)), bool(d.get("on", True))
            if path == "/comment":                  # 댓글 id 는 여기서 한 번만 만든다(inbox 로 개발 서버까지 같은 id)
                text, on = json.dumps({"cid": uuid.uuid4().hex, "author": str(d.get("author", "")), "body": text or ""}, ensure_ascii=False), bool(d.get("ai", False))
            elif path == "/marker":
                payload = json.loads(text or "{}")
                if not payload.get("mid"): payload["mid"] = uuid.uuid4().hex
                text = json.dumps(payload, ensure_ascii=False)
        except Exception: return self._send(400, {"ok": False, "message": "요청 형식이 잘못됐습니다"})
        con = D.connect()
        try:
            etype, apply = POSTS[path]
            ok, msg = apply(con, vid, text, on)
            if ok and role.role() == "service":     # 개발 서버로 보낼 입력을 inbox 에 쌓는다(분리 전 legacy 에서는 쌓지 않음 — 이미 같은 DB 가 원본)
                try: inbox.append(etype, vid, text=text, on=on)
                except Exception as ex: print("inbox 기록 실패:", ex, flush=True)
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
        self._send(200 if ok else 409, res)

    def log_message(self, *a): pass

if __name__ == "__main__":
    if not TOKEN_FILE.exists(): raise SystemExit(f"토큰 파일이 없습니다: {TOKEN_FILE}")
    print(f"의견 저장 서버 127.0.0.1:{PORT}", flush=True)
    ThreadingHTTPServer(("127.0.0.1", PORT), H).serve_forever()
