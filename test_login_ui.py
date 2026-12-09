"""로그인 창 화면 확인(Playwright). 임시 DB 로 입력 서버를 띄우고, 로그인 도우미 JS 가 든 페이지를 같은 주소(/yt_watch_later/)로 서비스해
  1) 처음 방문(로그인 안 됨) → 로그인 창이 자동으로 뜨는가  2) 닫으면 다시 안 뜨는가  3) 계정 만들기 → 쿠키 → 새로고침해도 창이 안 뜨는가
  4) 로그아웃 후 입력(저장) 시도 → 창이 뜨는가   를 확인한다.   실행: uv run --with playwright python test_login_ui.py [스크린샷폴더]"""
import http.server, os, pathlib, shutil, subprocess, sys, tempfile, threading, time, urllib.request

ROOT = pathlib.Path(__file__).resolve().parent
SHOTS = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else tempfile.mkdtemp())
SHOTS.mkdir(parents=True, exist_ok=True)
tmp = pathlib.Path(tempfile.mkdtemp()); (tmp / "data").mkdir()
shutil.copy(ROOT / "data" / "watchlater.db", tmp / "data" / "watchlater.db")
env = {**os.environ, "PYTHONPATH": str(ROOT), "YT_ROLE": "legacy", "OPINION_PORT": "18651"}
srv = subprocess.Popen([sys.executable, str(ROOT / "opinion_server.py")], cwd=tmp, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(3)

sys.path.insert(0, str(ROOT))
import markers, opinions
PAGE = ("<!doctype html><meta charset=utf-8><title>t</title><body><h1>테스트 홈</h1><div data-hl-item='video:x' data-hl-title='t' data-hl-url='x'><p>형광펜을 칠할 문장입니다.</p></div>"
        + markers.assets("index") + opinions.OP_JS + "</body>").encode()


class H(http.server.BaseHTTPRequestHandler):
    def _go(self):
        if self.path.startswith("/yt_watch_later/api/"):
            body = self.rfile.read(int(self.headers.get("Content-Length", 0) or 0)) if self.command == "POST" else None
            rq = urllib.request.Request("http://127.0.0.1:18651/" + self.path[len("/yt_watch_later/api/"):], data=body, method=self.command,
                                        headers={k: v for k, v in self.headers.items() if k.lower() in ("content-type", "cookie", "user-agent")})
            try: r = urllib.request.urlopen(rq)
            except urllib.error.HTTPError as ex: r = ex
            data = r.read(); self.send_response(r.status)
            for k in ("Content-Type", "Set-Cookie"):
                if r.headers.get(k): self.send_header(k, r.headers[k])
            self.send_header("Content-Length", str(len(data))); self.end_headers(); self.wfile.write(data)
        else:
            self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8"); self.send_header("Content-Length", str(len(PAGE))); self.end_headers(); self.wfile.write(PAGE)
    do_GET = do_POST = _go
    def log_message(self, *a): pass


web = http.server.ThreadingHTTPServer(("127.0.0.1", 18652), H); threading.Thread(target=web.serve_forever, daemon=True).start()
URL = "http://127.0.0.1:18652/yt_watch_later/"
res = []
def check(name, ok): res.append(ok); print(("PASS " if ok else "FAIL ") + name)

try:
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=os.environ.get("CHROME_PATH") or None); ctx = b.new_context(); pg = ctx.new_page()
        errs = []; pg.on("pageerror", lambda e: errs.append(str(e)))
        dlg = lambda: pg.locator("text=로그인이 필요합니다")
        pg.goto(URL); pg.wait_for_timeout(1500)
        pg.screenshot(path=str(SHOTS / "1_first_visit.png"))
        check("처음 방문: 로그인 창이 자동으로 뜸", dlg().count() == 1)
        check("계정 만들기 탭·이메일 입력칸 있음", pg.locator("input[type=email]").count() == 1 and pg.get_by_role("button", name="계정 만들기").count() == 1)
        pg.get_by_role("button", name="닫기").click(); pg.wait_for_timeout(300)
        check("닫으면 창이 사라짐", dlg().count() == 0)
        pg.reload(); pg.wait_for_timeout(1200)
        check("닫은 뒤 새로고침: 같은 탭에서는 다시 안 뜸", dlg().count() == 0)
        chip = pg.get_by_role("button", name="🔑 로그인"); check("왼쪽 아래 로그인 칩 있음", chip.count() == 1)
        chip.click(); pg.wait_for_timeout(300); check("칩을 누르면 창이 다시 뜸", dlg().count() == 1)
        pg.get_by_role("button", name="계정 만들기").first.click()
        pg.fill("input[type=email]", "ui@example.com"); pwd = pg.locator("input[type=password]")
        pwd.nth(0).fill("password1"); pwd.nth(1).fill("password1")
        pg.screenshot(path=str(SHOTS / "2_signup_form.png"))
        pg.locator("button", has_text="계정 만들기").last.click(); pg.wait_for_timeout(1500)
        check("계정 만들기 성공 → 창 닫히고 칩에 이메일 표시", dlg().count() == 0 and pg.locator("text=ui@example.com").count() == 1)
        pg.screenshot(path=str(SHOTS / "3_logged_in.png"))
        ck = [c for c in ctx.cookies() if c["name"] == "ytwl_session"]
        check("쿠키 ytwl_session 저장(HttpOnly, 만료 있음=장기)", bool(ck) and ck[0]["httpOnly"] and ck[0]["expires"] > time.time() + 300 * 86400)
        sid = sorted(sys.modules)  # noqa
        pg.reload(); pg.wait_for_timeout(1500)
        check("새로고침(쿠키 로그인): 창 안 뜨고 로그인 상태 유지", dlg().count() == 0 and pg.locator("text=ui@example.com").count() == 1)
        pg.evaluate("""(()=>{var p=document.querySelector('[data-hl-item] p'),r=document.createRange();r.setStart(p.firstChild,0);r.setEnd(p.firstChild,4);var s=window.getSelection();s.removeAllRanges();s.addRange(r)})()""")
        pg.locator("[data-hl-item] p").dispatch_event("mouseup"); pg.wait_for_timeout(300)
        pg.locator("#hl-pop .hl-sw[data-c=yellow]").click(); pg.wait_for_timeout(800)
        mk = pg.locator("mark.hl-m")
        check("형광펜 저장 및 칠하기 성공", mk.count() >= 1)
        mk.first.hover(); pg.wait_for_timeout(200)
        check("형광펜 마우스 오버 시 칠한 사람(ui@example.com) 툴팁 표시", "ui@example.com" in (pg.locator("#hl-tip").text_content() or "") and pg.locator("#hl-tip").is_visible())
        pg.locator("text=ui@example.com").first.click(); pg.wait_for_timeout(500)
        check("로그아웃 → 칩이 로그인으로 바뀜", pg.get_by_role("button", name="🔑 로그인").count() == 1)
        pg.evaluate("void ytwlFetch('api/star',{id:'zzz',on:true})"); pg.wait_for_timeout(800)      # 창을 닫기 전에는 끝나지 않는 약속이라 기다리지 않는다
        check("로그아웃 상태에서 입력 시도 → 로그인 창이 뜸", dlg().count() == 1)
        pg.screenshot(path=str(SHOTS / "4_on_write.png"))
        check("페이지 JS 오류 없음", not errs)
        b.close()
finally:
    srv.terminate(); web.shutdown()
    import sqlite3
    c = sqlite3.connect(tmp / "data" / "watchlater.db")
    print("login_log:", [tuple(r) for r in c.execute("select method,ok,email from login_log order by ts")])
    shutil.rmtree(tmp, ignore_errors=True)
print(f"결과 {sum(res)}/{len(res)} 통과 · 스크린샷 {SHOTS}")
sys.exit(0 if all(res) else 1)
