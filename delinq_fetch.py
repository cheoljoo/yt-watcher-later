"""'연체율 상승 시 대책' 사례의 장기 시계열 수집 — 웹 호출은 여기서만 한다. 결과는 DB 표 delinq_series / delinq_meta.

  uv run delinq_fetch.py            # 전부 받아 저장(실패한 계열은 이전 값 유지)
  uv run delinq_fetch.py us_card    # 하나만"""
import csv, datetime, io, json, re, sys, time, urllib.error, urllib.parse, urllib.request, zipfile
from xml.etree import ElementTree as ET
import db as D
import marketdata as M
import hubdata
import netfail
import delinq_data as S

DDL = """CREATE TABLE IF NOT EXISTS delinq_series(sid TEXT, date TEXT, value REAL, PRIMARY KEY(sid, date));
CREATE TABLE IF NOT EXISTS delinq_meta(sid TEXT PRIMARY KEY, name TEXT, unit TEXT, source TEXT, symbol TEXT, n INTEGER, first TEXT, last TEXT, fetched_at TEXT);"""


def _fred(series):
    t = M._get(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={urllib.parse.quote(series)}&cosd={S.START}", ua={"User-Agent": "curl/8.5.0"})
    return [(d, float(v)) for d, v in list(csv.reader(io.StringIO(t)))[1:] if v not in ("", ".")]


def _yahoo(sym):
    start = int(datetime.datetime(1985, 1, 1, tzinfo=datetime.timezone.utc).timestamp())
    t = M._get(f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(sym)}?period1={start}&period2={int(time.time()) + 172800}&interval=1mo")
    res = json.loads(t)["chart"]["result"][0]
    off = res["meta"].get("gmtoffset", 0)
    return [(datetime.datetime.fromtimestamp(a + off + 43200, datetime.timezone.utc).date().isoformat(), c)
            for a, c in zip(res["timestamp"], res["indicators"]["quote"][0]["close"]) if c is not None]


def _ecos_date(t):
    if "Q" in t: return f"{t[:4]}-{int(t[-1]) * 3 - 2:02d}-01"
    return f"{t[:4]}-{t[4:6] or '01'}-01" if len(t) > 4 else f"{t}-01-01"


def _ecos(symbol):
    stat, cyc, *items = symbol.split("/")
    key = M.secret("ECOS_API_KEY")
    if not key: raise RuntimeError("ECOS_API_KEY 없음")
    a, b = {"M": ("198501", "203012"), "Q": ("1985Q1", "2030Q4"), "A": ("1985", "2030")}[cyc]
    t = M._get(f"https://ecos.bok.or.kr/api/StatisticSearch/{key}/json/kr/1/1000/{stat}/{cyc}/{a}/{b}/{'/'.join(items)}")
    return [(_ecos_date(r["TIME"]), float(r["DATA_VALUE"])) for r in json.loads(t)["StatisticSearch"]["row"] if r["DATA_VALUE"] not in (None, "")]


_NY = {}
_NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"


def _nyfed_book():
    """뉴욕 연준 '가계부채·신용' 보고의 최신 분기 xlsx → {시트 이름: 행 목록[[(열, 값)]]}. 표준 라이브러리로 읽는다."""
    if _NY: return _NY
    t = datetime.date.today(); y, q = t.year, (t.month - 1) // 3 + 1
    for _ in range(5):
        q -= 1
        if q == 0: y, q = y - 1, 4
        url = f"https://www.newyorkfed.org/medialibrary/interactives/householdcredit/data/xls/HHD_C_Report_{y}Q{q}.xlsx"
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=60) as r: z = zipfile.ZipFile(io.BytesIO(r.read()))
            break
        except Exception as ex:
            if not (isinstance(ex, urllib.error.HTTPError) and ex.code in (403, 404)): netfail.record(url, ex, "뉴욕 연준 xlsx")       # 아직 안 나온 분기의 404 는 정상
            continue
    else: raise RuntimeError("뉴욕 연준 보고 파일을 받지 못함")
    rid = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
    rels = {r.get("Id"): r.get("Target") for r in ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))}
    strings = ["".join(t.text or "" for t in si.iter(_NS + "t")) for si in ET.fromstring(z.read("xl/sharedStrings.xml"))]
    for s in ET.fromstring(z.read("xl/workbook.xml")).find(_NS + "sheets"):
        name = s.get("name").strip()
        if not name.endswith("Data"): continue
        root = ET.fromstring(z.read("xl/" + rels[s.get(rid)].lstrip("/").replace("xl/", ""))); rows = []
        for row in root.iter(_NS + "row"):
            cells = {}
            for c in row.findall(_NS + "c"):
                v = c.find(_NS + "v")
                if v is None or v.text is None: continue
                cells[re.sub(r"\d", "", c.get("r"))] = strings[int(v.text)] if c.get("t") == "s" else v.text
            if cells: rows.append(cells)
        _NY[name] = rows
    return _NY


def _nyfed(symbol):
    """'시트 이름|열 제목' → [(분기 첫 달, 값)]."""
    sheet, column = symbol.split("|")
    rows = _nyfed_book()[sheet]
    col = next((k for r in rows for k, v in r.items() if v.strip().upper() == column.upper()), None)
    if col is None: raise RuntimeError(f"열 없음: {symbol}")
    out = []
    for r in rows:
        m = re.fullmatch(r"(\d\d):Q([1-4])", str(r.get("A", "")).strip())
        if m and col in r: out.append((f"20{m[1]}-{int(m[2]) * 3 - 2:02d}-01", float(r[col])))
    return out


def monthly(rows, how):
    by = {}
    for d, v in sorted(rows): by.setdefault(d[:7] + "-01", []).append(v)
    return {m: (sum(x) / len(x) if how == "avg" else x[-1]) for m, x in by.items()}


def _hub(src, symbol):
    """hub 를 거쳐 받는다(hub 가 받아 저장한다). 없거나 못 받으면 None."""
    if src == "yahoo": return hubdata.series("yahoo_monthly", symbol, None, "close")
    return hubdata.series(src, symbol)                      # fred 는 1990년부터, ecos 는 '통계표/주기/항목…'


def collect(con, sid, src, symbol, how):
    """{날짜: 값}. hub 의 값이 우선이고, hub 가 시작하기 전의 옛 구간은 DB 에 있으면 그것을, 처음이면 직접 받아 채운다."""
    direct = {"fred": _fred, "yahoo": _yahoo, "ecos": _ecos, "nyfed": _nyfed}[src]
    shared = None if src == "nyfed" else _hub(src, symbol)          # 뉴욕 연준은 hub 에 받는 기능이 없어 직접 받고 publish() 로 올린다
    if not shared: return monthly(direct(symbol), how), "직접"
    data = monthly(shared, how); first = min(data)
    if first <= S.START: return data, "hub"
    old = {d: v for d, v in load(con, sid).items() if d < first}
    if not old:
        try: old = {d: v for d, v in monthly(direct(symbol), how).items() if d < first}
        except Exception: old = {}                           # 옛 구간이 원래 없는 계열도 있다
    return {**old, **data}, "hub+옛 구간" if old else "hub"


def publish(h):
    """delinq_series(옛 구간 포함 전체)를 hub 의 yt-watcher-later 자료로도 저장. 반환: 바뀐 행 수."""
    con = D.connect(); con.executescript(DDL); n = 0
    for m in con.execute("SELECT * FROM delinq_meta").fetchall():
        rows = [(d, "value", v) for d, v in load(con, m["sid"]).items()]
        n += h.put("yt-watcher-later", f"delinq:{m['sid']}", rows, unit=m["unit"], note=f"{m['name']} · {m['source']} {m['symbol']}")
    return n


def load(con, sid):
    con.executescript(DDL)
    return {r[0]: r[1] for r in con.execute("SELECT date, value FROM delinq_series WHERE sid=? ORDER BY date", (sid,))}


def run(only=None):
    con = D.connect(); con.executescript(DDL)
    for sid, name, unit, src, symbol, how in S.SERIES:
        if only and sid != only: continue
        try:
            data, via = collect(con, sid, src, symbol, how)
            if len(data) < 8: raise RuntimeError(f"값이 {len(data)}개뿐")
            con.execute("DELETE FROM delinq_series WHERE sid=?", (sid,))
            con.executemany("INSERT INTO delinq_series VALUES(?,?,?)", [(sid, d, v) for d, v in sorted(data.items())])
            ks = sorted(data)
            con.execute("INSERT OR REPLACE INTO delinq_meta VALUES(?,?,?,?,?,?,?,?,?)", (sid, name, unit, src, symbol, len(ks), ks[0], ks[-1], D.now()))
            con.commit(); print(f"{sid:13s} {len(ks):4d}개 {ks[0][:7]} ~ {ks[-1][:7]} 마지막 {data[ks[-1]]:.3f} ({via})")
        except Exception as ex:
            print(f"{sid:13s} 실패: {type(ex).__name__} {str(ex)[:120]} (이전 값 유지)")


def run_if_stale():
    """오늘 이미 받은 계열은 건너뛰고, 오늘 못 받은(또는 오래된) 계열만 받는다 — 네트워크가 끊겼던 날 일부만 받았어도 다음 실행에서 채워진다. 실패해도 호출한 쪽 실행에는 영향 없다."""
    con = D.connect(); con.executescript(DDL)
    fresh = {r[0] for r in con.execute("SELECT sid FROM delinq_meta WHERE substr(fetched_at,1,10)=?", (D.today(),))}
    todo = [x for x in [x[0] for x in S.SERIES] if x not in fresh]
    if not todo: return False
    for sid in todo: run(sid)
    return True


if __name__ == "__main__":
    run(sys.argv[1] if len(sys.argv) > 1 else None)
