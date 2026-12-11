"""처리 날짜별 HTML 리포트 생성 (reports/YYYY-MM-DD.html, reports/index.html)."""
import json, pathlib, html
import db as D
import evalscore, checkstar, chartlegend
from html import escape as e

OUT = pathlib.Path("reports")
CAT_ICON = {"경제": "📈", "AI": "🤖", "IT": "💻", "정치·사회": "🏛️", "과학·건강": "🔬", "기타": "📌"}
KIND_ICON = {"indicator": "📊", "stock": "💹", "event": "📅"}
ST_ICON = {"pending": "⏳", "confirmed": "✅", "refuted": "❌", "partial": "➗", "unknown": "❔"}
def favicon(emoji):
    """이모지를 SVG 파비콘(data URI)으로. 따옴표까지 모두 퍼센트 인코딩해 속성이 깨지지 않게 한다."""
    import urllib.parse
    svg = f"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'><text y='52' font-size='52'>{emoji}</text></svg>"
    return "data:image/svg+xml," + urllib.parse.quote(svg, safe="")
CSS = """:root{--bg:#fafaf8;--fg:#1c1c1a;--mu:#6b6b66;--card:#fff;--bd:#e3e2dc;--ac:#2b5fd9;--chip:#eef1fa}
@media(prefers-color-scheme:dark){:root{--bg:#161614;--fg:#ecebe6;--mu:#9a9990;--card:#1f1f1c;--bd:#33332f;--ac:#7ea2f5;--chip:#262b3a}}
body{margin:0;background:var(--bg);color:var(--fg);font:15px/1.6 system-ui,'Noto Sans KR',sans-serif}
main{max-width:860px;margin:0 auto;padding:24px 16px 64px}h1{font-size:22px}h2{font-size:15px;margin:18px 0 6px;color:var(--mu)}
a{color:var(--ac)}.card{background:var(--card);border:1px solid var(--bd);border-radius:10px;padding:16px 18px;margin:16px 0}
.card h3{margin:0 0 4px;font-size:17px}.meta{color:var(--mu);font-size:13px}.chip{display:inline-block;background:var(--chip);border-radius:99px;padding:1px 10px;margin:2px 4px 2px 0;font-size:12.5px}
.chip.cat{font-weight:600}table{border-collapse:collapse;width:100%;font-size:13.5px}td,th{border-top:1px solid var(--bd);padding:5px 8px;text-align:left;vertical-align:top}
main{counter-reset:vc}section.vc>h3::before{counter-increment:vc;content:"#" counter(vc) "  ";color:var(--ac);font-weight:700}table.num{counter-reset:n}table.num tr+tr>td:first-child::before{counter-increment:n;content:counter(n) ". ";font-weight:700;color:var(--ac)}ul{margin:4px 0;padding-left:20px}.cat-h{font-size:19px;margin:34px 0 4px;padding-bottom:4px;border-bottom:2px solid var(--ac);color:var(--fg)}.sub-h{font-size:15px;margin:20px 0 -4px;color:var(--ac)}.due{border-left:4px solid #d9822b}.st-pending{color:#b86e00}.st-confirmed{color:#1a8a4a}.st-refuted{color:#c0392b}.rst{display:inline-block;border-radius:99px;padding:0 9px;margin-right:6px;font-size:11.5px;font-weight:700;line-height:1.7;vertical-align:middle;white-space:nowrap;color:#fff}.rst-preview{background:#6b7280}.rst-selected{background:#1a8a4a}.rst-drop{background:#c92a2a}.nosc{display:inline-block;background:#c92a2a;color:#fff;border-radius:99px;padding:0 9px;margin-right:6px;font-size:11.5px;font-weight:700;line-height:1.7;vertical-align:middle;white-space:nowrap}
.notice{background:#eefaf1;border:1px solid #8ce99a;border-left:5px solid #2f9e44;border-radius:10px;padding:10px 16px;margin:8px 0 14px;font-size:14px}
.notice b.nh{color:#1b6e2d;display:block;margin-bottom:4px}.notice ul{margin:2px 0 0;padding-left:18px}
@media(prefers-color-scheme:dark){.notice{background:rgba(47,158,68,.14);border-color:#2b8a3e;border-left-color:#40c057}.notice b.nh{color:#8ce99a}}"""

def L(s):
    try: return json.loads(s) if s else []
    except Exception: return []

FLOAT = """<style>.fl{position:fixed;right:12px;bottom:18px;z-index:50;display:flex;flex-direction:column;gap:6px}
.fl button{width:42px;height:42px;border-radius:50%;border:1px solid var(--bd);background:var(--card);color:var(--fg);font-size:17px;cursor:pointer;box-shadow:0 2px 8px rgba(0,0,0,.25);opacity:.85}
.fl button:hover{opacity:1;background:var(--ac);color:#fff}</style>
<div class=fl><button type=button title='맨 앞(위)으로' aria-label='맨 앞으로' onclick="window.scrollTo({top:0,behavior:'smooth'})">⏫</button>
<button type=button title='중간으로' aria-label='중간으로' onclick="window.scrollTo({top:(document.documentElement.scrollHeight-window.innerHeight)/2,behavior:'smooth'})">⏺</button>
<button type=button title='맨 뒤(아래)로' aria-label='맨 뒤로' onclick="window.scrollTo({top:document.documentElement.scrollHeight,behavior:'smooth'})">⏬</button></div>"""

def page(title, body, icon="▶️"):
    global _NOSC, _TREND_MAP
    _NOSC = _TREND_MAP = None
    checkstar.reset()
    import auth as AUTH
    if "class='ck-star" in body: body += checkstar.ASSETS
    if "data-lgw" in body: body += chartlegend.ASSETS
    if "window.ytwlFetch" not in body: body += AUTH.JS
    return f"<!doctype html><html lang=ko><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'><title>{e(title)}</title><link rel=icon type=image/svg+xml href='{favicon(icon)}'><style>{CSS}main{{visibility:hidden}}</style><main><div class=meta style='display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap'><span id=ytwl-top-id></span><span>🕒 만든 시각 {D.now().replace('T', ' ')}</span></div>{body}</main>{FLOAT}</html>"

def wd(day):
    """처리 이름(2026-12-07_0100-agy 또는 2026-12-07)의 요일 '(월)'. 날짜가 아니면 빈 문자열."""
    import datetime
    try: return "(" + "월화수목금토일"[datetime.date.fromisoformat(str(day)[:10]).weekday()] + ")"
    except ValueError: return ""

def llm_note(llm):
    return f"<p class=meta>🤖 글 작성 AI 모델: <b>{e(llm)}</b> · 그래프·계산값은 코드가 만듭니다</p>"

def _git(*args):
    import pathlib, subprocess
    try:
        p = subprocess.run(["git", "-C", str(pathlib.Path(__file__).resolve().parent), *args], capture_output=True, text=True, timeout=20)
    except Exception: return ""
    return p.stdout.strip() if p.returncode == 0 else ""

def code_note(files):
    """이 페이지를 만든 코드: 파일마다 그 파일이 마지막으로 커밋된 번호(GitHub 링크). 그 뒤에 고치고 커밋하지 않았으면 '(커밋 전)'을 덧붙인다.
    한 번도 커밋하지 않은 새 파일은 번호 없이 '(커밋 전)'."""
    import pathlib, re
    root = pathlib.Path(__file__).resolve().parent
    m = re.search(r"github\.com[:/](.+?)(?:\.git)?$", _git("remote", "get-url", "origin"))
    items = []
    for f in files:
        if not (root / f).is_file(): raise ValueError(f"write_article: 코드 파일이 없습니다: {f}")
        h = _git("log", "-1", "--format=%h", "--", f)
        name = f"<code>{e(f)}</code>" + (f" @<code>{e(h)}</code>" if h else "")
        if h and m: name = f"<a href='{e(f'https://github.com/{m.group(1)}/blob/{h}/{f}')}' target=_blank rel=noopener>{name}</a>"
        items.append(name + (" (커밋 전)" if _git("status", "--porcelain", "--", f) else ""))
    return f"<p class=meta>🧮 사용한 코드: {' · '.join(items)}</p>"

def write_article(key, title, body, icon, con=None, *, llm, code):
    """따로 만드는 글 페이지(reports/<key>.html)는 반드시 이 함수로 쓴다. 맨 아래에 댓글 칸이 붙고 DB 의 기존 댓글이 담긴다.
    llm 은 본문을 실제로 쓴 AI 모델 이름, code 는 본문·계산에 쓴 파일 목록(둘 다 필수, 페이지 위에 표시).
    댓글은 key 로 저장되므로 한 번 공개한 key 는 바꾸지 않는다."""
    import comments
    OUT.mkdir(exist_ok=True)
    (OUT / f"{key}.html").write_text(page(title, llm_note(llm) + code_note(code) + body + comments.block(key, con), icon), encoding="utf-8")

# 자막(스크립트)을 확보하지 못한 영상 — 제목 앞에 NO SCRIPT 배지를 붙인다. '날짜·주제별 보기'의 Script 실패와 같은 기준.
_NOSC = None
NOSC_BADGE = "<span class=nosc title='자막을 확보하지 못해 제목·설명·댓글만으로 분석'>NO SCRIPT</span>"

def no_script_ids():
    global _NOSC
    if _NOSC is None:
        _NOSC = {r[0] for r in D.connect().execute("SELECT id FROM videos WHERE status='done' AND COALESCE(transcript_status, CASE WHEN COALESCE(transcript,'')<>'' THEN 'ok' ELSE 'none' END)<>'ok'")}
    return _NOSC

def nosc(vid):
    return NOSC_BADGE if vid in no_script_ids() else ""

_TREND_MAP = None

def trend_id(con, name):
    """name 이 indicator_trends.html 에 그려지는 지표(별칭·띄어쓰기/대소문자 차이 포함)이면 대표 indicator id, 없으면 None."""
    global _TREND_MAP
    if _TREND_MAP is None:
        import datetime, indicators, indicator_trends
        cut = (datetime.date.today() - datetime.timedelta(days=int(indicator_trends.YEARS * 365.25))).isoformat()
        shown = {r[0] for r in con.execute(
            "SELECT DISTINCT i.id FROM indicators i JOIN indicator_values v ON v.indicator_id=i.id "
            "WHERE i.alias_of IS NULL AND v.value IS NOT NULL AND v.date>=?", (cut,))}
        all_rows = con.execute("SELECT id, name, alias_of FROM indicators ORDER BY id").fetchall()
        parent = {r["id"]: r["alias_of"] for r in all_rows}
        def root(iid):
            seen = set()
            while iid not in seen and parent.get(iid):
                seen.add(iid); iid = parent[iid]
            return iid
        exact, norm = {}, {}
        for r in all_rows:
            rid = root(r["id"])
            if rid in shown:
                exact[r["name"]] = rid
                norm.setdefault(indicators._key(r["name"]), rid)
        _TREND_MAP = (exact, norm)
    nm = (name or "").strip()
    if not nm: return None
    exact, norm = _TREND_MAP
    if nm in exact: return exact[nm]
    import indicators
    return norm.get(indicators._key(nm))

def _trend_name(con, name):
    tid = trend_id(con, name)
    return f"<a href='indicator_trends.html?id={tid}'><b>{e(name)}</b></a>" if tid else f"<b>{e(name)}</b>"

def dur(s): return f"{s//3600}:{s%3600//60:02d}:{s%60:02d}" if s and s >= 3600 else (f"{s//60}:{s%60:02d}" if s else "-")
def num(n): return f"{n:,}" if isinstance(n, int) else "-"

def checks_table(rows, with_video=False, page_url=""):
    if not rows: return ""
    h = "<table class=num><tr><th>📅 확인일<th>🎯 대상<th>🔎 확인할 것 / 영상의 예상<th>상태·결과</tr>"
    for c in rows:
        res = f"<span class=st-{c['status']}>{ST_ICON.get(c['status'], '')} {e(c['status'])}</span>"
        if c["checked_at"]: res += f" ({e(c['checked_at'])} · 🤖 {e(c['llm'] or '-')})<br>{e(c['result'] or '')}{('<br><span class=meta>📈 업로드→확인일 변화: ' + e(c['since_upload']) + '</span>') if c['since_upload'] else ''}<br><i>{e(c['opinion'] or '')}</i> {e(c['reason'] or '')}"
        vid = f"<br>{nosc(c['video_id'])}<span class=meta>{e((c['title'] or '')[:40])}</span>" if with_video else ""
        tr_at = f" id='ck-{c['id']}' data-hl-item='check:{c['id']}' data-hl-title='확인 항목: {e(c['target'])}' data-hl-url='{e(page_url)}#ck-{c['id']}'" if with_video else ""
        h += f"<tr{tr_at}><td>{e(c['check_date'])}{checkstar.button(c['id'])}<td>{KIND_ICON.get(c['kind'], '')} {e(c['target'])}{vid}<td>{e(c['what_to_check'])}<br><span class=meta>예상: {e(c['expectation'])}</span>{('<br><span class=meta>🟢 맞을 때: ' + e(c['if_right']) + '</span>') if c['if_right'] else ''}{('<br><span class=meta>🔴 틀릴 때: ' + e(c['if_wrong']) + '</span>') if c['if_wrong'] else ''}<td>{res}</tr>"
    return h + "</table>"

def other_runs(con, v):
    """같은 영상을 다른 도구·모델이 분석한 결과(있으면)를 접어서 나란히 보여준다."""
    main = (v["engine"] or "claude", v["model"] or "")
    rows = con.execute("SELECT * FROM analysis_runs WHERE video_id=? ORDER BY run_at DESC", (v["id"],)).fetchall()
    seen, out = {main}, ""
    for r in rows:
        key = (r["engine"], r["model"])
        if key in seen: continue
        seen.add(key)
        res = json.loads(r["analysis_json"])
        pts = "".join(f"<li>{e(x)}</li>" for x in res.get("summary_points", []))
        diff = "" if (r["category"], r["subtag"]) == (v["category"], v["subtag"]) else " <b>(분류가 다름)</b>"
        out += (f"<details><summary>🤖 다른 분석: {e(r['engine'])} · {e(r['model'])} — {e(r['category'])}/{e(r['subtag'])}{diff} · 확인항목 {r['n_checks']}개 · 링크 {r['n_links']}개</summary>"
                f"<p><b>{e(r['one_liner'] or '')}</b></p><ul>{pts}</ul><p class=meta>{e(r['source'] or '')} · {e(r['run_at'])}</p></details>")
    return out

def card(con, v):
    vid = v["id"]
    tags = [r["tag"] for r in con.execute("SELECT tag FROM tags WHERE video_id=? AND level=3", (vid,))]
    ppl = con.execute("SELECT name,role FROM people WHERE video_id=?", (vid,)).fetchall()
    lks = con.execute("SELECT url,kind,context FROM links WHERE video_id=?", (vid,)).fetchall()
    chk = con.execute("SELECT * FROM checks WHERE video_id=? ORDER BY check_date", (vid,)).fetchall()
    item_url = f"{(v['run_id'] or v['processed_date'] or '')}.html#v-{vid}"
    h = f"<section class='card vc' id='v-{vid}' data-hl-item='video:{e(vid)}' data-hl-title='{e(v['title'] or vid)}' data-hl-url='{e(item_url)}'><h3>{nosc(vid)}<a href='{e(v['url'])}'>{e(v['title'])}</a></h3>"
    h += f"<div class=meta>👤 {e(v['owner'] or '-')} 님이 저장 · 📺 <a href='{e(v['channel_url'] or '#')}'>{e(v['channel'] or '')}</a> · 업로드 {e(v['upload_date'] or '-')} · {dur(v['duration_sec'])} · 조회 {num(v['view_count'])} · 👍 {num(v['like_count'])} · 댓글 {num(v['comment_count'])}"
    h += f" · 본 날짜 {e(v['watched_at'] or '미기록')}"
    h += f" · 🤖 {e(v['engine'] or 'claude')} · {e(v['model'] or '-')}</div>"
    for d in con.execute("SELECT owner,playlist_name,seen_at FROM dup_seen WHERE video_id=?", (vid,)):
        h += f"<div class=meta>♻️ {e(d['owner'])} 님의 {e(d['playlist_name'] or '')} 에도 저장됨 (발견 {e((d['seen_at'] or '')[:10])}) — 이미 분석해서 다시 하지 않았습니다</div>"
    ts = v["transcript_status"]
    if ts == "pending_retry": h += f"<div class=meta>⚠ 스크립트 없음 — {e(v['transcript_retry_at'])} 재시도 예정. 현재 분석은 제목·설명·댓글 기반</div>"
    elif ts == "meta_only": h += f"<div class=meta style='color:#e8590c'>📝 <b>자막을 받지 못해(YouTube 429) 제목·설명·댓글만으로 분석했습니다 — 내용 정확도가 낮습니다.</b> 자막은 {e(v['transcript_retry_at'] or '')} 이후 다시 받아 보고, 받으면 다시 분석합니다 (시도 {v['transcript_attempts'] or 1}/5)</div>"
    elif ts == "gave_up": h += "<div class=meta style='color:#e8590c'>📝 <b>자막 확보 실패(재시도 후 포기)</b> — 분석은 제목·설명·댓글 기반이라 내용 정확도가 낮습니다</div>"
    elif ts == "none": h += "<div class=meta>⚠ 스크립트 없음. 분석은 제목·설명·댓글 기반</div>"
    h += f"<div><span class='chip cat'>{CAT_ICON.get(v['category'], '📌')} {e(v['category'])}</span><span class=chip>{e(v['subtag'])}</span>" + "".join(f"<span class=chip>{e(t)}</span>" for t in tags) + "</div>"
    h += f"<p><b>{e(v['one_liner'])}</b></p>" + "<ul>" + "".join(f"<li>{e(l[2:])}</li>" for l in v["summary"].splitlines() if l.startswith("- ")) + "</ul>"
    if v["macro_phase"]:
        h += f"<h2>🧭 매크로 국면</h2><p><b>{e(v['macro_phase'])}</b><br><span class=meta>{e(v['macro_phase_reason'] or '')}</span></p>"
        ind = L(v["indicators_to_watch"])
        if ind: h += "<h2>📊 봐야 할 지표</h2><ul>" + "".join(f"<li><b>{e(i['name'])}</b> — {e(i['why'])}</li>" for i in ind) + "</ul>"
    if chk:
        t = evalscore.tally({vid: {st: sum(1 for c in chk if c["status"] == st) for st in {c["status"] for c in chk}}}, [vid])
        h += f"<h2>⏳ 나중에 확인할 것 <span class=meta style='font-weight:400'>— {evalscore.line(t)}</span></h2>" + checks_table(chk)
    h += other_runs(con, v)
    if ppl: h += "<h2>🧑 등장 인물</h2><ul>" + "".join(f"<li>{e(p['name'])} <span class=meta>{e(p['role'])}</span></li>" for p in ppl) + "</ul>"
    if lks: h += "<h2>🔗 언급된 소스/링크</h2><ul>" + "".join(f"<li>[{e(l['kind'])}] <a href='{e(l['url'])}'>{e(l['url'])}</a> <span class=meta>{e(l['context'])}</span></li>" for l in lks) + "</ul>"
    les = L(v["lessons"])
    if les: h += "<h2>🎓 이 영상에서 배울 점</h2><ul>" + "".join(f"<li>{e(x)}</li>" for x in les) + "</ul>"
    trk = (L(v["analysis_json"]) or {})
    trk = trk.get("track_metrics") if isinstance(trk, dict) else None
    if trk: h += "<h2>📈 지표로 추적 (배울 점·확인할 것에서)</h2><ul>" + "".join(f"<li>{_trend_name(con, i.get('name') or '')} — {e(i.get('why') or '')}</li>" for i in trk) + "</ul>"
    biz = L(v["business"])
    if biz:
        icon = {"가능": "💰", "조건부": "🟡", "어려움": "⚪"}.get(biz.get("possible"), "💰")
        h += f"<h2>{icon} 돈 버는 사업이 될 수 있나</h2><p><b>{e(biz.get('possible', ''))}</b> — {e(biz.get('idea', ''))}</p><p><b>어떻게</b> {e(biz.get('how', ''))}</p>"
    if v["comments_insight"] and v["comments_insight"] != "없음": h += f"<h2>💬 댓글에서 의미 있는 내용</h2><p>{e(v['comments_insight'])}</p>"
    import opinions
    return h + opinions.box(con, vid) + "</section>"

CAT_ORDER = ["경제", "AI", "IT", "정치·사회", "과학·건강", "기타"]

def vkey(v):                                   # 오래된 것 -> 최신 (YouTube 업로드일, 같으면 처리 순서)
    return (v["upload_date"] or "9999-99-99", v["processed_at"] or "")

def grouped(vs):
    """카테고리 -> 서브태그(비슷한 것끼리) -> 날짜 오름차순.  서브태그 묶음도 가장 오래된 영상 순."""
    cats = {}
    for v in vs: cats.setdefault(v["category"] or "기타", {}).setdefault(v["subtag"] or "기타", []).append(v)
    order = sorted(cats, key=lambda c: CAT_ORDER.index(c) if c in CAT_ORDER else len(CAT_ORDER))
    return [(c, [(t, sorted(items, key=vkey)) for t, items in
                 sorted(cats[c].items(), key=lambda kv: min(vkey(x) for x in kv[1]))]) for c in order]

def backlog_block(con):
    rows = con.execute("SELECT b.* FROM backlog b WHERE b.video_id NOT IN (SELECT id FROM videos WHERE status='done') ORDER BY b.pos").fetchall()
    if not rows: return "<p class=meta>⏳ 분석 대기 영상 0개 — 모두 처리됨</p>"
    import tomllib; mx = tomllib.loads(open("config.toml", encoding="utf-8").read()).get("max_analyze", 30)
    items = "".join(f"<li>👤 {e(r['owner'] or '-')} · {e(r['title'] or r['video_id'])}</li>" for r in rows[:100])
    more = f"<li>… 외 {len(rows) - 100}개</li>" if len(rows) > 100 else ""
    return (f"<section class='card due'><h3>⏳ 아직 분석되지 않은 영상 {len(rows)}개</h3>"
            f"<p class=meta>한 번 실행할 때 Claude 분석은 최대 {mx}개까지입니다. 남은 영상은 다음 실행(매일 새벽 1시)에서 재생목록 앞쪽부터 이어서 처리합니다.</p>"
            f"<details><summary>목록 보기</summary><ul>{items}{more}</ul></details></section>")

def build_day(con, day):
    vs = con.execute("SELECT * FROM videos WHERE COALESCE(run_id,processed_date)=? AND status='done'", (day,)).fetchall()
    done = con.execute("SELECT c.*, v.title FROM checks c LEFT JOIN videos v ON v.id=c.video_id WHERE c.checked_at=? AND c.status!='pending' ORDER BY c.check_date, c.id", (day[:10],)).fetchall()
    g = grouped(vs)
    body = f"<h1>🗓️ {wd(day)} {e(day)} 처리 리포트</h1><p class=meta>영상 {len(vs)}개 · 카테고리별 → 비슷한 주제(2단계 태그)별 → 업로드일 오래된 순 · <a href='index.html'>🏠 홈</a></p>"
    import report_extra, daynews
    body += daynews.block(con, day)
    body += report_extra.macro_block(con, day[:10], f"{day}.html")
    if day[:10] == D.today(): body += backlog_block(con)
    toc = "".join(f"<a class=chip href='#c{i}'>{CAT_ICON.get(c, '📌')} {e(c)} {sum(len(x) for _, x in subs)}</a>" for i, (c, subs) in enumerate(g))
    body += f"<p>{toc}</p>"
    if done:                              # 확인한 항목은 접어 둔다. 접힌 상태에서도 별표 수가 보인다(checkstar 의 .ck-count)
        body += f"<section class='card due'><details class=ck-done><summary><h3>✅ {e(day[:10])}에 확인한 항목 ({len(done)})</h3><span class='ck-count meta'></span> <span class=meta>— 눌러서 펼치기</span></summary>{checks_table(done, True, f'{day}.html')}</details></section>"
    else: body += f"<section class='card due'><h3>✅ {e(day[:10])}에 확인한 항목 (0)</h3><p class=meta>이날 확인한 항목이 없습니다.</p></section>"
    for i, (c, subs) in enumerate(g):
        body += f"<h2 class=cat-h id='c{i}'>{CAT_ICON.get(c, '📌')} {e(c)} <span class=meta>({sum(len(x) for _, x in subs)})</span></h2>"
        for t, items in subs:
            body += f"<h3 class=sub-h>{e(t)} <span class=meta>({len(items)}) · {e(items[0]['upload_date'] or '-')} ~ {e(items[-1]['upload_date'] or '-')}</span></h3>"
            body += "".join(card(con, v) for v in items)
    import opinions, markers
    (OUT / f"{day}.html").write_text(page(f"{wd(day)} {day} 리포트", opinions.OP_CSS + body + opinions.OP_JS + markers.assets(day), "🗓️"), encoding="utf-8")


FLOW_CSS = """<style>
.flow{display:flex;flex-wrap:wrap;align-items:stretch;gap:6px;margin:8px 0}
.flow .st{flex:1 1 150px;border:1px solid var(--bd);border-radius:10px;padding:8px 10px;background:var(--chip);font-size:13px}
.flow .st b{display:block;margin-bottom:2px}.flow .st small{color:var(--mu)}
.flow .ar{align-self:center;color:var(--mu);font-size:18px}
.smap{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:8px;margin:8px 0}
.smap a.n{display:block;border:1px solid var(--bd);border-radius:10px;padding:8px 10px;text-decoration:none;font-size:13px}
.sg{margin:12px 0}.sh{font-weight:700;font-size:14.5px;border-bottom:1px solid var(--bd);padding-bottom:3px}.smap a.n.sub{margin-left:16px;border-style:dashed}
.smap a.n b{display:block;color:var(--ac)}.smap a.n small{color:var(--mu)}
</style>"""

HOME_RUNS = 5               # 홈의 처리 목록에 보여 주는 최근 리포트 수(전체는 daynews.html)
SITEMAP_RECENT = 3          # 사이트 맵에서 New Business·지표 연결은 최근 것만 보여 주고 전체 개수를 적는다

def _recent_subs():
    """(New Business 하위 항목, 전체 수, 지표 연결 하위 항목, 전체 수) — 날짜 최신순, 같은 날이면 목록에 나중에 넣은 것 먼저."""
    import importlib, linkage_data as LD, newbiz
    metas = [importlib.import_module(m).META for m in newbiz.ARTICLES]
    pick = lambda xs: sorted(reversed(xs), key=lambda x: x["date"], reverse=True)[:SITEMAP_RECENT]
    nb = [(f"newbiz_{m['slug']}.html", f"└ {m['title']}", m["verdict"], True) for m in pick(metas)]
    lk = [(f"linkage_{c['id']}.html", f"└ {c['title']}", c["question"], True) for c in pick(LD.CASES)]
    return nb, len(metas), lk, len(LD.CASES)

def _recent_reports():
    """(액션 보고서 하위 항목 최근 SITEMAP_RECENT 개, 전체 수)."""
    con = D.connect()
    rows = con.execute("SELECT path, title, summary, done_at FROM action_reports WHERE done_at IS NOT NULL ORDER BY done_at DESC").fetchall()
    return [(e(r["path"]), e(f"└ {r['title'] or '보고서'}"), e(f"{(r['done_at'] or '')[:10]} · {r['summary'] or ''}"[:120]), True) for r in rows[:SITEMAP_RECENT]], len(rows)

def how_block():
    st = [("1️⃣ 수집","재생목록 → yt-dlp<br><small>자막·메타·댓글 (fetch_list, collect, fetcher)</small>"),
          ("2️⃣ 분석","Claude/agy 가 JSON 생성<br><small>요약·분류·배울 점·사업성·확인 항목 (work.py, analyze.py)</small>"),
          ("3️⃣ 저장","SQLite data/watchlater.db<br><small>이미 분석한 영상은 다시 안 함 (db.py, main.py)</small>"),
          ("4️⃣ 보강","지표 설명·시세·의미 해설·매크로 위치·확인 판정<br><small>(indicators.py, autocheck.py)</small>"),
          ("5️⃣ 리포트","DB만 읽어 HTML/JSON 생성<br><small>(report.py, report_extra.py, stats.py, highlight.py)</small>"),
          ("6️⃣ 공개","reports/ → nginx<br><small>psncs.iptime.org/yt_watch_later/</small>")]
    flow = '<span class=ar>›</span>'.join(f"<div class=st><b>{a}</b>{b}</div>" for a, b in st)
    biz, n_biz, cases, n_cases = _recent_subs()
    reps, n_reps = _recent_reports()
    tree = [("📊 지표", [("indicators.html", "📊 지표 대시보드", "설명·시세·의미·매크로 (AI 표기)"),
                         ("indicator_trends.html", "📉 지표 추이", "날짜별 그래프·중요한 날(주별 큰 일)·상황 설명"),
                         ("linkage.html", f"🔗 지표 연결(복합지수) · 전체 {n_cases}개", f"이어진 지표를 묶어 분석하는 사례 모음 · 아래는 최근 {len(cases)}개")] + cases +
                        [("leading.html", "🧭 선행지수 정리", "선행지표의 방향·투자 의견·선행 관계 그래프(시차 슬라이더)")]),
            ("🎬 투자 방식", [("seodaeri.html", "📺 서대리TV", "규칙·매매 이력 차트·따라 하는 법·지금 상태(매일 갱신)"),
                            ("kimyoungik.html", "🎓 김영익 교수", "교재+영상: 국면별 비중·점검 지표·지금 상태(매일 갱신)"),
                            ("seojunsik.html", "🏛️ 서준식 교수", "채권형 주식 계산기·자산배분 원칙·금리 기준·지금 상태")]),
            ("💡 New Business", [("newbiz.html", f"💡 New Business · 전체 {n_biz}개", f"사업 아이템 조사 모음(목록·요약) · 아래는 최근 {len(biz)}개")] + biz),
            ("📑 액션 보고서", [("action_report_list.html", f"📑 액션 보고서 · 전체 {n_reps}개", f"액션에서 요청해 AI 가 조사·작성한 보고서 모음 · 아래는 최근 {len(reps)}개")] + reps),
            ("💰 부자들", [("rich.html", "💰 부자들", "한국 부자들의 투자 방법 매일 3개(10억~100억 2 + 100억 초과~300억 1)")]),
            ("✅ 나의 확인 사항", [("checks_pending.html", "⏳ 앞으로 확인할 것", "확인 예정 항목(예상이 맞을 때/틀릴 때 포함)"),
                               ("checks_done.html", "✅ 확인한 것", "판정 결과(주제·신호·기간 선택)"),
                               ("opinions.html", "💬 나와 AI 의견", "내가 남긴 의견과 AI 의견"),
                               ("actions.html", "🎯 액션", "직접 해봐야 할 것(동영상·나의 의견)과 처리완료"),
                               ("highlights.html", "⭐ 인상 깊은 영상", "왼쪽 목록·오른쪽 상세"),
                               ("markers.html", "🖍️ 형광펜", "홈·일일 리포트에서 형광펜으로 표시한 문장 모음(색·개수 필터)"),
                               ("my_todo.html", "✅ 개인 할 일 (My Todo)", "로그인한 계정의 개인 할 일·마감일·완료 사유 관리"),
                               ("todo.html", "📝 TODO", "나중에 만들 것(의견·액션 가능)")]),
            ("📈 나의 성향", [("stats.html", "📈 시청 성향", "많이 보는 채널·인물(주제별 TOP30)"),
                            ("stats_channels.html", "📺 모든 채널", "시청한 모든 채널")]),
            ("🗂️ 리포트", [("#runs", "🗓️ 실행별 리포트", "카테고리 → 주제 → 영상 카드 (아래 최근 목록, 전체는 날짜별 큰 경제 사건 페이지)"),
                         ("daynews.html", "📰 날짜별 큰 경제 사건", "하루에 한국·해외 1개씩, 지역·분류·기간 선택"),
                         ("browse.html", "🗂️ 날짜·주제별 보기", "업로드일 최신순, 주제·기간·페이지 크기 선택"),
                         ("tags.html", "🏷️ 태그별 보기", "카테고리 → 주제 → 태그 계층, 태그 여러 개로 좁히기"),
                         ("guide.html", "📘 서비스 가이드", "서비스 소개·사이트 맵 스냅샷·항목별 설명·등록 정보"),
                         ("watchlater.json", "🧾 전체 데이터", "JSON")])]
    def tile(x):
        u, t, d = x[:3]; sub = len(x) > 3
        return f"<a class='n{' sub' if sub else ''}' href='{u}'><b>{t}</b><small>{d}</small></a>"
    smap = "".join(f"<div class=sg><div class=sh>{g}</div><div class=smap>{''.join(tile(x) for x in items)}</div></div>" for g, items in tree)
    return (FLOW_CSS + "<details class=card><summary><b>🔧 이 페이지는 어떻게 만들어지나</b></summary>"
            "<p class=meta>매일 01:00 cron → run_skill.sh --agy (flock 으로 중복 실행 방지). 수집·DB·리포트는 코드가 하고, LLM 은 JSON 만 만든다. 모든 페이지는 실행 끝에 코드가 다시 만든다.</p>"
            f"<div class=flow>{flow}</div>"
            "</details>"
            f"<details class=card><summary><b>🗺️ 사이트 맵</b></summary><div class=smap>{smap}</div></details>")

def build_all(con):
    OUT.mkdir(exist_ok=True)
    import todo; todo.sync(con)
    import action_report; action_report.build(con)
    days = [r[0] for r in con.execute("SELECT DISTINCT COALESCE(run_id,processed_date) k FROM videos WHERE status='done' AND processed_date IS NOT NULL ORDER BY 1 DESC")]
    import daynews
    news = daynews.load(con)
    run_days = {d[:10] for d in days}
    days += [x for x in (daynews._day(n, 1) for n in news) if x not in run_days]
    days.sort(reverse=True)
    for d in days: build_day(con, d)
    rows, shown = [], set()
    for d in days:
        n, cats = con.execute("SELECT count(*), group_concat(DISTINCT category) FROM videos WHERE COALESCE(run_id,processed_date)=? AND status='done'", (d,)).fetchone()
        who = ", ".join(r[0] or "-" for r in con.execute("SELECT DISTINCT owner FROM videos WHERE COALESCE(run_id,processed_date)=? AND status='done'", (d,)))
        nck = con.execute("SELECT count(*) FROM checks WHERE checked_at=? AND status!='pending'", (d[:10],)).fetchone()[0]    # 날짜 페이지의 '확인한 항목' 수와 같다
        rows.append(f"<tr><td><a href='{d}.html'>{wd(d)} {d}</a><td>{n}<td>{nck}<td>👤 {e(who)}<td>{' '.join(CAT_ICON.get(x, '📌') + e(x) for x in (cats or '').split(',') if x)}</tr>")
        if d[:10] not in shown: rows[-1] += daynews.home_row(news, d, 5); shown.add(d[:10])      # 같은 날 실행이 여럿이면 사건은 한 번만
    runs_table = lambda xs, ident: f"<table id={ident}><tr><th>🗓️ 처리(날짜_시분-LLM)<th>영상 수<th>확인한 수<th>저장한 사람<th>카테고리</tr>{''.join(xs)}</table>"
    daynews.build(con, days, runs_table(rows, "all-runs"), len(rows))
    pend = con.execute("SELECT count(*) FROM checks WHERE status='pending'").fetchone()[0]
    last = D.today()          # 오늘 새벽 실행에서 처리된 것만 홈에 보여준다(지난 날의 것은 확인한 것·나와 AI 의견 페이지에서 찾아 본다)
    yday = con.execute("SELECT c.*, v.title FROM checks c LEFT JOIN videos v ON v.id=c.video_id WHERE c.checked_at=? ORDER BY c.check_date, c.id", (last,)).fetchall()
    late = con.execute("SELECT c.*, v.title FROM checks c LEFT JOIN videos v ON v.id=c.video_id WHERE c.status='pending' AND c.check_date<? ORDER BY c.check_date", (D.today(),)).fetchall()
    import role
    notice = ("<div class=notice><b class=nh>📢 새로 추가된 주요 기능</b><ul>"
              "<li><b>웹 입력 로그인 및 입력자(Who) 관리</b> <span class=meta>(외부 개방 대비)</span></li>"
              "<li><b><a href='markers.html'>본문 문장 형광펜 &amp; 형광펜 모음</a></b></li>"
              "<li><b><a href='actions.html'>액션 실행 계획('무엇을 직접 해볼 것인가') 입력란 추가</a></b></li>"
              "</ul></div>")
    body = notice + f"<h1>▶️ {e(role.label())} YouTube 나중에 볼 동영상 리포트</h1><p class=meta><a href='checks_pending.html'>⏳ 앞으로 확인할 것</a> · <a href='checks_done.html'>✅ 확인한 것</a> · <a href='indicators.html'>📊 지표</a> · <a href='indicator_trends.html'>📉 지표 추이</a> · <a href='stats.html'>📈 시청 성향</a> · <a href='highlights.html'>⭐ 인상 깊은 영상</a> · <a href='markers.html'>🖍️ 형광펜</a> · <a href='browse.html'>🗂️ 날짜·주제별 보기</a> · <a href='tags.html'>🏷️ 태그별 보기</a> · <a href='newbiz.html'>💡 New Business</a> · <a href='seodaeri.html'>📺 서대리TV 투자 방식</a> · <a href='kimyoungik.html'>🎓 김영익 교수 투자 방식</a> · <a href='seojunsik.html'>🏛️ 서준식 교수 투자 방식</a> · <a href='leading.html'>🧭 선행지수 정리</a> · <a href='linkage.html'>🔗 지표 연결(복합지수)</a> · <a href='daynews.html'>📰 큰 경제 사건</a> · <a href='rich.html'>💰 부자들</a> · <a href='opinions.html'>💬 나와 AI 의견</a> · <a href='actions.html'>🎯 액션</a> · <a href='action_report_list.html'>📑 액션 보고서</a> · <a href='todo.html'>📝 TODO</a> · <a href='my_todo.html'>✅ 개인 할 일</a> · <a href='guide.html'>📘 가이드</a> · <a href='watchlater.json'>전체 데이터(JSON)</a> · <a href='/'>홈</a></p>"
    import search
    body = body.replace("</h1>", "</h1>" + search.widget(), 1)      # 제목 바로 아래 검색창
    body += how_block()
    body += backlog_block(con)
    import opinions as OPN
    opn = OPN.day_block(con, last, {c["video_id"] for c in yday})
    body += f"<section class=card><h3>✅ 어제 확인한 항목 ({len(yday)})</h3><p class=meta>확인일이 어제까지인 항목을 {e(last[:10])} 새벽 실행에서 AI가 판정한 결과입니다. 오늘 날짜 항목은 내일 새벽에 확인합니다.</p>"
    body += checks_table(yday, True, "index.html") if yday else f"<p class=meta>{e(last[:10])}에 확인한 항목이 없습니다.</p>"
    body += opn + "</section>"
    import action_report as ARP
    body += ARP.home_block(con, last)
    import rich as RICHP
    body += RICHP.home_block(con)
    if late:                      # 한 번 실행의 판정 수를 넘겨 밀린 것은 읽을 거리가 아니므로 접어 둔다
        import autocheck
        body += (f"<section class='card due'><details class=ck-done><summary><h3>🟠 확인 차례를 기다리는 항목 ({len(late)})</h3><span class='ck-count meta'></span> <span class=meta>— 눌러서 펼치기</span></summary>"
                 f"<p class=meta>확인일이 지난 항목은 오래된 것부터 한 번 실행에 {autocheck.per_run()}개씩 확인합니다(평소에는 하루 한 번). 남은 것(사용량 한도 등으로 못 한 것 포함)은 다음 실행에서 이어서 합니다.</p>{checks_table(late, True, 'index.html')}</details></section>")
    body += runs_table(rows[:HOME_RUNS], "runs")
    if len(rows) > HOME_RUNS: body += f"<p><a href='{daynews.PAGE}#all'>🗓️ 최근 {HOME_RUNS}개만 보입니다 · 전체 처리 리포트 {len(rows)}개와 날짜별 큰 경제 사건 보기 ›</a></p>"
    import markers
    (OUT / "index.html").write_text(page("WL 리포트", body + markers.assets("index")), encoding="utf-8")
    import report_extra; report_extra.build(con)
    import stats; stats.build(con)
    import indicator_trends; indicator_trends.build(con)
    import highlight; highlight.build(con)
    import browse; browse.build(con)
    import tagview; tagview.build(con)
    import newbiz; newbiz.build()
    import seodaeri; seodaeri.build(con)
    import kimyoungik; kimyoungik.build(con)
    import seojunsik; seojunsik.build(con)
    import leading; leading.build(con)
    import opinions; opinions.build(con)
    import search; search.build(con)
    import linkage; linkage.build(con)
    import rich; rich.build(con)
    import actions; actions.build(con)
    markers.build(con)
    todo.build(con)
    import mytodo; mytodo.build(con)
    import guide; guide.build(con)
    print(f"리포트 생성: {OUT.resolve()}/index.html ({len(days)}일)", flush=True)
