"""전날의 가장 큰 경제 사건(day_events): 하루에 한국 1개 · 해외 1개.
- 새벽 실행이 '어제'(한국 시간)의 사건을 웹 검색으로 찾는다(work.py 의 'daynews' 단계). 날짜 D 의 실행·리포트·홈 목록에는 D-1 의 사건이 붙는다.
- 실행을 걸러 빈 날은 다음 실행에서 채운다(최근 BACK 일 안, 이 기능으로 처음 모은 날 뒤의 빈 날만 — 그 전 날짜를 거슬러 채우지는 않는다).
- 확인하지 못한 지역은 저장하지 않는다(다음 실행에서 다시 찾는다). 주별 큰 일(events.py, 지표 추이용)과는 별개다."""
import datetime, urllib.parse
from html import escape as e
import db as D
import events as EVT

BACK = 7                    # 빈 날을 거슬러 채우는 범위(일)
REGIONS = [("kr", "🇰🇷 한국"), ("world", "🌍 해외")]
_ITEM = {"type": "object", "required": ["title", "detail", "category", "source", "url"], "properties": {
    "title": {"type": "string"}, "detail": {"type": "string"}, "category": {"type": "string", "enum": EVT.CATS}, "source": {"type": "string"}, "url": {"type": "string"}}}
SCHEMA = {"type": "object", "required": ["days"], "properties": {"days": {"type": "array", "items": {
    "type": "object", "required": ["date"] + [k for k, _ in REGIONS], "properties": {"date": {"type": "string"}, **{k: _ITEM for k, _ in REGIONS}}}}}}

PROMPT = ("입력의 각 date(한국 시간 기준 하루)에 대해, 그날 일어났거나 발표된 일 중 '경제에 가장 큰 영향을 준 사건'을 한국(kr) 1개, 해외(world, 미국 포함 한국 밖) 1개씩 고르세요. "
          "뽑는 기준은 경제·금융시장에 미친 영향의 크기입니다: 중앙은행 결정, 물가·고용·성장률·수출 발표, 주가·환율·금리·유가의 큰 움직임, 관세·재정·규제, 대형 기업 실적·인수·상장, 그리고 경제에 크게 영향을 준 정치·전쟁·재난. "
          "★웹 검색 필수★ 당신의 기억은 낡았습니다. 날짜(연·월·일)를 넣어 검색해 후보를 여러 개 비교한 뒤 고르고, 검색에서 확인한 사실만 쓰세요. 그 날짜의 일이 맞는지 기사 날짜로 확인하세요(전날·지난주 일을 쓰지 않기). "
          "해외는 시차 때문에 그날 미국 장이 아직 끝나지 않았을 수 있습니다. 끝나지 않은 장의 종가를 추정해 쓰지 말고, 한국 시간으로 그날 안에 나온 발표·마감 결과만 쓰세요. "
          "주말·휴일이라 시장이 쉬었으면 그날 나온 가장 큰 경제 발표나 사건을 고르세요. "
          "각 지역 객체: title=25자 안팎 제목, detail=두 문장 이내(무슨 일이고 경제에 어떤 영향이 났는지, 숫자 포함), category=목록 중 하나, source=매체·기관 이름, "
          "url=검색 결과의 '기사 한 건' 주소를 그대로 복사(검색 도구가 준 긴 중계 주소도 그대로 넣기, 사이트 첫 화면 주소나 짐작한 주소는 금지). "
          "확인하지 못한 지역은 title·detail·source·url 을 빈 문자열로 두세요. 지어내지 마세요. 입력의 모든 date 를 한 번씩 그대로 반환하세요.")


def _day(d, n): return (datetime.date.fromisoformat(d) + datetime.timedelta(days=n)).isoformat()


def event_date(run_day):
    """처리 날짜(또는 실행 이름 '날짜_시분-LLM') → 그 리포트에 붙는 사건 날짜(전날)."""
    return _day(run_day[:10], -1)


def pending_dates(con):
    """조사할 날짜(오래된 것부터): 어제, 그리고 이미 모으기 시작한 뒤에 비어 있는 최근 날."""
    today = D.today(); done = {r[0] for r in con.execute("SELECT date FROM day_events GROUP BY date HAVING count(*) >= ?", (len(REGIONS),))}
    first = con.execute("SELECT min(date) FROM day_events").fetchone()[0]
    days = [_day(today, -n) for n in range(BACK, 0, -1)]
    return [d for d in days if d not in done and (d == days[-1] or (first and d > first))]


def task_body(dates):
    return "\n".join(f"date={d} (한국 시간 {d} 00:00~24:00, {'월화수목금토일'[datetime.date.fromisoformat(d).weekday()]}요일)" for d in dates)


def article_url(url):
    """기사 주소만 받는다. 사이트 첫 화면이나 주소가 아닌 값은 빈 문자열(제목은 남기고 링크만 뺀다)."""
    url = url.strip(); p = urllib.parse.urlsplit(url)
    return url if p.scheme in ("http", "https") and p.netloc and (p.path.strip("/") or p.query) else ""


def apply(con, data):
    """반환: 저장한 사건 수. 오늘 이후·범위 밖 날짜와 확인하지 못한 지역은 버린다."""
    today, n = D.today(), 0
    for r in data["days"]:
        d = r["date"]
        try: ok = _day(today, -BACK - 1) <= datetime.date.fromisoformat(d).isoformat() < today
        except ValueError: ok = False
        if not ok: continue
        for key, _ in REGIONS:
            it = r[key]
            if not it["title"].strip(): continue
            con.execute("INSERT OR REPLACE INTO day_events(date,region,title,detail,category,source,url,llm,searched_at) VALUES(?,?,?,?,?,?,?,?,?)",
                        (d, key, it["title"].strip(), it["detail"].strip(), it["category"], it["source"].strip(), article_url(it["url"]), D.llm_tag(), D.now()))
            n += 1
    con.commit()
    return n


def load(con):
    """{날짜: {지역: 행}}"""
    out = {}
    for r in con.execute("SELECT * FROM day_events"): out.setdefault(r["date"], {})[r["region"]] = dict(r)
    return out


def _link(x, text):
    return f"<a href='{e(x['url'])}' target=_blank rel=noopener>{text}</a>" if x["url"] else text


def block(con, run_day):
    """날짜별 리포트 맨 위 칸. 그 전날의 사건이 없으면 빈 문자열."""
    d = event_date(run_day); got = load(con).get(d)
    if not got: return ""
    h = f"<section class=card><h3>📰 전날({e(d)})의 가장 큰 경제 사건</h3>"
    for key, label in REGIONS:
        x = got.get(key)
        if not x: h += f"<p><b>{label}</b> <span class=meta>확인하지 못했습니다</span></p>"; continue
        src = _link(x, e(x["source"] or "원문") + " ›") if x["url"] else e(x["source"]) + " (기사 링크 없음)"
        h += f"<p id='dn-{e(d)}-{key}' data-hl-item='daynews:{e(d)}:{key}' data-hl-title='큰 경제 사건({e(d)} {e(label)}): {e(x['title'])}' data-hl-url='{e(run_day)}.html#dn-{e(d)}-{key}'><b>{label}</b> <span class=chip>{e(x['category'])}</span><br><b>{e(x['title'])}</b><br>{e(x['detail'])}<br><span class=meta>{src} · 🤖 {e(x['llm'] or '-')}</span></p>"
    return h + f"<p class=meta><a href='{PAGE}'>날짜별로 모아 보기 ›</a></p>" + "<p class=meta>AI 가 웹 검색으로 고른 것이라 '가장 큰 일'의 판단은 다를 수 있습니다. 해외는 시차 때문에 그날 밤(한국 시간)에 끝나지 않은 장은 담기지 않습니다.</p></section>"


def home_row(events, run_day, columns):
    """홈의 처리 목록에서 그날 행 바로 아래에 붙는 한 줄(events=load() 결과). 없으면 빈 문자열."""
    d = event_date(run_day); got = events.get(d)
    if not got: return ""
    parts = "".join(f"<br><b>{label}</b> {_link(got[k], e(got[k]['title']))}" for k, label in REGIONS if k in got)
    return f"<tr class=dn id='dn-home-{e(d)}' data-hl-item='daynews:{e(d)}' data-hl-title='큰 경제 사건({e(d)})' data-hl-url='{e(run_day)}.html'><td colspan={columns}><span class=meta>📰 전날({e(d[5:])}) 큰 경제 사건 · <a href='{PAGE}'>모아 보기 ›</a></span>{parts}</tr>"


PAGE = "daynews.html"       # 날짜별로 모은 목록


def build(con, days=(), runs_table="", n_runs=0):
    """모아 보는 페이지(reports/daynews.html): 사건 하나가 한 칸. 지역·분류·기간·작성 AI 로 거른다. days=처리 리포트 이름 목록(그날 리포트 링크용).
    아래에는 전체 처리 리포트 표(runs_table, 홈에는 최근 몇 개만 있다)를 붙인다."""
    import auth as AUTH, report as R, listfilter as LF
    dwho = {}
    for m in con.execute("SELECT m.item_key, a.email FROM text_markers m JOIN accounts a ON a.id=m.account_id WHERE m.item_key LIKE 'daynews:%'"):
        parts = str(m[0]).split(":")
        if len(parts) >= 3: dwho.setdefault((parts[1], parts[2]), set()).add(m[1])
        else: dwho.setdefault((parts[1], ""), set()).add(m[1])
    label = dict(REGIONS); order = {k: i for i, (k, _) in enumerate(REGIONS)}
    rows = sorted(con.execute("SELECT * FROM day_events").fetchall(), key=lambda r: order.get(r["region"], 9))
    rows.sort(key=lambda r: r["date"], reverse=True)                    # 최신 날짜 먼저, 같은 날은 한국 → 해외
    page_of = {}
    for d in sorted(days, reverse=True): page_of.setdefault(event_date(d), d)       # 같은 날 실행이 여럿이면 마지막 실행
    n_days = len({r["date"] for r in rows})
    runs = f"<h2 id=all>🗓️ 전체 처리 리포트 ({n_runs})</h2><p class=meta>최신순 · 날짜를 누르면 그날 리포트가 열립니다 · 위의 선택 칸은 사건 목록에만 적용됩니다</p><section class=card style='overflow-x:auto'>{runs_table}</section>" if runs_table else ""
    body = (f"<h1>📰 날짜별 큰 경제 사건</h1><p class=meta>하루에 한국 1개 · 해외 1개 · 모두 {len(rows)}건({n_days}일) · 새벽 실행에서 전날(한국 시간)의 사건을 AI 가 웹 검색으로 고릅니다 · "
            "<a href='index.html'>🏠 홈</a> · <a href='#all'>전체 처리 리포트 ↓</a></p><p class=meta>'가장 큰 일'의 판단은 사람마다 다를 수 있고 요약이 틀릴 수 있습니다. 해외는 시차 때문에 그날 밤(한국 시간)에 끝나지 않은 장은 담기지 않습니다.</p>")
    if not rows:
        (R.OUT / PAGE).write_text(R.page("큰 경제 사건", body + "<p class=meta>아직 모은 사건이 없습니다.</p>" + runs, "📰"), encoding="utf-8"); return
    body += LF.bar([("region", "🌏 지역", [(k, v) for k, v in REGIONS]),
                    ("cat", "🏷️ 분류", [(c, c) for c, _ in LF.counted(r["category"] or "기타경제" for r in rows)]),
                    ("llm", "🤖 작성 AI", LF.counted(r["llm"] or "-" for r in rows)),
                    ("who", "👤 Who", AUTH.who_options(con, [w for ws in dwho.values() for w in ws]))], date_label="사건 날짜")
    items = ""
    for r in rows:
        wd = "월화수목금토일"[datetime.date.fromisoformat(r["date"]).weekday()]
        src = _link(r, e(r["source"] or "원문") + " ›") if r["url"] else e(r["source"] or "") + " (기사 링크 없음)"
        rep = f" · <a href='{e(page_of[r['date']])}.html'>그날 처리 리포트 ›</a>" if r["date"] in page_of else ""
        ws = sorted(dwho.get((r["date"], r["region"]), set()) | dwho.get((r["date"], ""), set()))
        items += (f"<section class=card id='dn-{e(r['date'])}-{e(r['region'])}' data-hl-item='daynews:{e(r['date'])}:{e(r['region'])}' data-hl-title='큰 경제 사건({e(r['date'])} {e(label.get(r['region'], r['region']))}): {e(r['title'])}' data-hl-url='daynews.html#dn-{e(r['date'])}-{e(r['region'])}'{LF.item(r['date'], region=r['region'], cat=r['category'] or '기타경제', llm=r['llm'] or '-', who=ws)}>"
                  f"<div class=meta>📅 {e(r['date'])} ({wd}) · <b>{label.get(r['region'], e(r['region']))}</b> <span class=chip>{e(r['category'] or '기타경제')}</span></div>"
                  f"<h3>{e(r['title'])}</h3><p>{e(r['detail'])}</p><div class=meta>{src} · 🤖 {e(r['llm'] or '-')}{rep}</div></section>")
    import markers
    body += f"<div>{items}</div>" + LF.tail() + runs + markers.assets("daynews")
    (R.OUT / PAGE).write_text(R.page("큰 경제 사건", body, "📰"), encoding="utf-8")
