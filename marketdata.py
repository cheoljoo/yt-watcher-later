"""실제 시세 수집(키 불필요): Yahoo Finance chart API(주가·지수·환율·금리·원자재·코인), FRED CSV(미국 거시지표·BIS 한국 주택가격),
금융투자협회 FreeSIS(고객예탁금·신용융자 잔고 등 증시 자금).
반환: [(YYYY-MM-DD, 값), ...] 오래된 순. 실패하면 None."""
import csv, datetime, io, json, time, urllib.request, urllib.parse
import netfail
import hubdata

UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) yt-watcher-later"}

def _get(url, tries=3, ua=UA):
    last = None
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=ua), timeout=20) as r: return r.read().decode("utf-8")
        except Exception as ex:
            last = ex; time.sleep(2 * (i + 1))
    if last is not None: netfail.record(url, last, "시세 받기")        # 조용히 None 만 돌려주면 실패가 보이지 않는다
    return None

def yahoo(symbol, back=None):
    """back: 며칠 전부터 받을지(1회성 이력 채우기용). 없으면 최근 6개월."""
    since = (datetime.date.today() - datetime.timedelta(days=back or 183)).isoformat()
    shared = hubdata.yahoo_daily(symbol, since)
    if shared: return shared
    rng = "range=6mo" if not back else f"period1={int(time.time()) - back * 86400}&period2={int(time.time()) + 172800}"
    t = _get(f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(symbol)}?{rng}&interval=1d")
    try:
        res = json.loads(t)["chart"]["result"][0]
        ts, cl = res["timestamp"], res["indicators"]["quote"][0]["close"]
        off = res["meta"].get("gmtoffset", 0)
        out = [(datetime.datetime.fromtimestamp(a + off, datetime.timezone.utc).date().isoformat(), c) for a, c in zip(ts, cl) if c is not None]
        return out or None
    except Exception: return None

YOY = {"CPIAUCSL", "CPILFESL", "PCEPI", "PCEPILFE", "M2SL", "WALCL", "GDPC1", "INDPRO", "RSAFS"}   # 지수/레벨 -> 전년 대비 %

def fred(series, back=None):
    start = (datetime.date.today() - datetime.timedelta(days=max(900, back or 0))).isoformat()
    shared = hubdata.series("fred", series + ("|pc1" if series in YOY else ""), start)
    if shared: return shared
    t = _get(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={urllib.parse.quote(series)}&cosd={start}{'&transformation=pc1' if series in YOY else ''}", ua={"User-Agent": "curl/8.5.0"})
    try:
        rows = [(d, float(v)) for d, v in list(csv.reader(io.StringIO(t)))[1:] if v not in ("", ".")]
        return rows or None
    except Exception: return None

ENV_FILE = __import__("pathlib").Path.home() / ".config" / "yt-watcher-later" / "env"
ENV_FILES = (ENV_FILE, __import__("pathlib").Path(__file__).resolve().parent / ".env")       # 프로젝트 안 .env(git 에 올리지 않음)도 읽는다

def secret(name):
    """~/.config/yt-watcher-later/env 또는 프로젝트의 .env (KEY=값 줄, 권한 600)에서 키를 읽는다. 환경변수가 있으면 그것을 우선. 없으면 None."""
    import os
    if os.environ.get(name): return os.environ[name]
    for f in ENV_FILES:
        try:
            for line in f.read_text(encoding="utf-8").splitlines():
                k, _, v = line.partition("=")
                if k.strip() == name and not line.lstrip().startswith("#"):
                    v = v.strip(); return v[1:-1] if len(v) > 1 and v[0] in "\"'" and v[-1] == v[0] else v
        except Exception: pass
    return None

def ecos(symbol, back=None):
    """한국은행 ECOS(인증키 필요: ~/.config/yt-watcher-later/env 의 ECOS_API_KEY). symbol = "통계표/주기/항목1[/항목2..][|옵션...]"
    주기 M(월)·Q(분기)·D(일)·A(연). 옵션: diff = 전기 대비 증감, yoy = 월간 전년동월비(%), ma3 = 3기간 이동평균, scale=배율, minus=항목코드(같은 통계표·주기의 다른 항목을 날짜별로 뺌: 금리 스프레드),
    예) 901Y062/M/P63AC , 151Y005/M/11100A0|diff|scale=0.001 , 817Y002/D/010300000|minus=010200000 (회사채 AA- 3년 − 국고채 3년)"""
    key = secret("ECOS_API_KEY")        # hub 가 받으면 쓰지 않는다(직접 받을 때만)
    if not key and hubdata.hub() is None: return None
    try:
        main, *opts = symbol.split("|"); stat, cyc, *items = main.split("/")
        today = datetime.date.today(); back_d = today - datetime.timedelta(days=max(back or 0, 1100 if cyc in ("M", "Q", "A") else 200) + (400 if "yoy" in opts else 0))
        fmt = {"M": lambda d: d.strftime("%Y%m"), "D": lambda d: d.strftime("%Y%m%d"), "A": lambda d: d.strftime("%Y"),
               "Q": lambda d: f"{d.year}Q{(d.month - 1) // 3 + 1}"}[cyc]
        def fetch_rows(its):
            first_month = (back_d.month - 1) // 3 * 3 + 1 if cyc == "Q" else 1 if cyc == "A" else back_d.month
            since = f"{back_d:%Y-%m-%d}" if cyc == "D" else f"{back_d.year}-{first_month:02d}-01"
            shared = hubdata.series("ecos", "/".join([stat, cyc, *its]), since)
            if shared: return shared
            t = _get(f"https://ecos.bok.or.kr/api/StatisticSearch/{key}/json/kr/1/10000/{stat}/{cyc}/{fmt(back_d)}/{fmt(today)}/" + "/".join(its))
            rows = []
            for r in json.loads(t)["StatisticSearch"]["row"]:
                p, v = r["TIME"], r["DATA_VALUE"]
                if v in (None, ""): continue
                d = (f"{p[:4]}-{p[4:6]}-01" if cyc == "M" else f"{p[:4]}-{int(p[5]) * 3 - 2:02d}-01" if cyc == "Q" else f"{p[:4]}-{p[4:6]}-{p[6:8]}" if cyc == "D" else f"{p[:4]}-01-01")
                rows.append((d, float(v)))
            rows.sort()
            return rows
        rows = fetch_rows(items)
        for o in opts:
            if o.startswith("minus="):
                other = dict(fetch_rows([o[6:]])); rows = [(d, v - other[d]) for d, v in rows if d in other]
        for o in opts:
            if o == "diff": rows = [(rows[i][0], rows[i][1] - rows[i - 1][1]) for i in range(1, len(rows))]
            elif o.startswith("scale="): rows = [(d, v * float(o[6:])) for d, v in rows]
            elif o == "yoy": rows = [(rows[i][0], (rows[i][1] / rows[i - 12][1] - 1) * 100) for i in range(12, len(rows)) if rows[i - 12][1]]     # 월간 전년동월비(%)
            elif o == "ma3": rows = [(rows[i][0], sum(v for _, v in rows[i - 2:i + 1]) / 3) for i in range(2, len(rows))]
        return rows or None
    except Exception: return None

# ── 빅테크 재무(SEC EDGAR XBRL, 키 불필요) ────────────────────────────────
SEC_CIK = {"MSFT": "0000789019", "GOOGL": "0001652044", "AMZN": "0001018724", "META": "0001326801"}      # 분기 말이 3·6·9·12월이라 달력 분기로 합산할 수 있는 4사
SEC_TAGS = {"OCF": ["NetCashProvidedByUsedInOperatingActivities"],
            "CAPEX": ["PaymentsToAcquirePropertyPlantAndEquipment", "PaymentsToAcquireProductiveAssets"],
            "DEBT": ["LongTermDebtNoncurrent", "LongTermDebt"],
            "DEBTCUR": ["LongTermDebtCurrent", "DebtCurrent"]}                       # 1년 안에 갚아야 하는 부채(차환 부담)
_SEC_CACHE = {}

def _sec_facts(cik):
    if cik not in _SEC_CACHE:
        _SEC_CACHE[cik] = json.loads(_get(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json", ua={"User-Agent": "yt-watcher-later personal research"}))["facts"]["us-gaap"]
    return _SEC_CACHE[cik]

def _quarters(units):
    """공시(10-Q·10-K)의 기간 값 -> {분기말: 그 분기만의 값}. 현금흐름은 누적(3·6·9·12개월)으로 공시되므로 직전 누적을 뺀다."""
    best = {}
    for u in units:
        if u.get("form") not in ("10-Q", "10-K") or "start" not in u: continue
        k = (u["start"], u["end"])
        if k not in best or u["filed"] > best[k]["filed"]: best[k] = u            # 정정 공시는 나중 것을 쓴다
    out = {}
    for (st, en), u in sorted(best.items(), key=lambda kv: (kv[0][1], kv[0][0])):
        days = (datetime.date.fromisoformat(en) - datetime.date.fromisoformat(st)).days
        if days < 120: out.setdefault(en, u["val"]); continue                       # 3개월 값
        prev = [(e2, v["val"]) for (s2, e2), v in best.items() if s2 == st and e2 < en]
        if prev:
            pe, pv = max(prev)
            if 70 <= (datetime.date.fromisoformat(en) - datetime.date.fromisoformat(pe)).days <= 110: out.setdefault(en, u["val"] - pv)
    return out

def _instants(units):
    best = {}
    for u in units:
        if u.get("form") in ("10-Q", "10-K") and "start" not in u:
            if u["end"] not in best or u["filed"] > best[u["end"]]["filed"]: best[u["end"]] = u
    return {e: u["val"] for e, u in best.items()}

def sec(symbol, back=None):
    """symbol = "BIGTECH:OCF|CAPEX|FCF|DEBT" — 마이크로소프트·알파벳·아마존·메타 4사 합산(분기, 십억 달러). FCF = 영업현금흐름 − 설비투자. DEBT = 분기 말 장기부채 잔액."""
    try:
        grp, kind = symbol.split(":")
        yoy = kind.endswith("_YOY")
        if yoy: kind = kind[:-4]
        per = {}
        for tk, cik in SEC_CIK.items():
            facts = _sec_facts(cik)
            def merged(k):
                out = {}
                for tag in SEC_TAGS[k]:                                      # 태그가 회사·연도마다 달라 다음 태그로 메운다
                    if tag in facts:
                        u = facts[tag]["units"]["USD"]
                        for e, v in (_instants(u) if k in ("DEBT", "DEBTCUR") else _quarters(u)).items(): out.setdefault(e, v)
                return out
            instant = kind in ("DEBT", "DEBTCUR")
            if kind == "FCF":
                o, c = merged("OCF"), merged("CAPEX")
                per[tk] = {e: o[e] - c[e] for e in o if e in c}
            elif kind == "DEBTCUR":                                   # 1년 내 만기 부채가 없으면 항목 자체가 공시되지 않으므로 장기부채가 있는 분기는 없는 칸을 0 으로 본다
                cur = merged("DEBTCUR")
                per[tk] = {e: cur.get(e, 0.0) for e in merged("DEBT")}
            else: per[tk] = merged(kind)
        dates = set.intersection(*[set(v) for v in per.values()])
        cut = (datetime.date.today() - datetime.timedelta(days=max(back or 0, 1500))).isoformat()
        rows = sorted((d, sum(per[t][d] for t in per) / 1e9) for d in dates if d >= cut)
        if yoy:                                                                   # 같은 분기의 4분기 전 대비 증가율(%)
            by = {d: v for d, v in rows}; out = []
            for d, v in rows:
                p = f"{int(d[:4]) - 1}{d[4:]}"
                if by.get(p): out.append((d, (v / by[p] - 1) * 100))
            rows = out
        return rows or None
    except Exception: return None

def rone(symbol, back=None):
    """한국부동산원 R-ONE OpenAPI(인증키 필요: ~/.config/yt-watcher-later/env 의 RONE_API_KEY).
    symbol = "통계표ID/주기/지역(CLS_ID)/항목(ITM_ID)[|scale=배율]"  주기 MM(월)·WK(주). 예) A_2024_00554/MM/500001/100001 = 전국 아파트 매매거래 호수
    CLS_ID·ITM_ID 로 걸러 마지막 두 쪽(최근 값 수십 개)만 받는다."""
    key = secret("RONE_API_KEY")
    if not key: return None
    try:
        main, *opts = symbol.split("|"); sid, cyc, cls, itm = main.split("/")
        base = f"https://www.reb.or.kr/r-one/openapi/SttsApiTblData.do?KEY={key}&Type=json&STATBL_ID={sid}&DTACYCLE_CD={cyc}&CLS_ID={cls}&ITM_ID={itm}"
        def page(i, size): return json.loads(_get(f"{base}&pIndex={i}&pSize={size}"))["SttsApiTblData"]
        total = page(1, 1)[0]["head"][0]["list_total_count"]; size = 24; last = (total + size - 1) // size
        npg = 2 if not back else max(2, back // (7 if cyc == "WK" else 30) // size + 2)       # 이력 채우기는 필요한 만큼 더 뒤 쪽까지
        rows = []
        for i in {max(1, last - k) for k in range(npg)}: rows += page(i, size)[1]["row"]
        out = {}
        for r in rows:
            if r["DTA_VAL"] is None: continue
            p = str(r["WRTTIME_IDTFR_ID"])
            d = (f"{p[:4]}-{p[4:6]}-01" if cyc == "MM" else str(r.get("WRTTIME_DESC") or "")[:10])
            if len(d) == 10: out[d] = float(r["DTA_VAL"])
        rows = sorted(out.items())
        for o in opts:
            if o.startswith("scale="): rows = [(d, v * float(o[6:])) for d, v in rows]
        return rows or None
    except Exception: return None

def kofia(symbol, back=None):
    """금융투자협회 FreeSIS(키 불필요). symbol = "표ID:열[:배율]" — 열은 TMPV2 처럼, 배율은 값에 곱할 수(기본 1e-6 = 백만원 → 조원).
    예) STATSCU0100000060BO:TMPV2 = 투자자예탁금(조원), STATSCU0100000070BO:TMPV2 = 신용거래융자 잔고(조원)."""
    try:
        obj, col, *sc = symbol.split(":"); scale = float(sc[0]) if sc else 1e-6
        end = datetime.date.today(); start = end - datetime.timedelta(days=max(200, back or 0))
        body = json.dumps({"dmSearch": {"tmpV40": "1000000", "tmpV41": "1", "tmpV1": "D", "tmpV45": start.strftime("%Y%m%d"),
                                         "tmpV46": end.strftime("%Y%m%d"), "OBJ_NM": obj}}).encode()
        for i in range(3):
            try:
                req = urllib.request.Request("https://freesis.kofia.or.kr/meta/getMetaDataList.do", data=body, headers={
                    "Content-Type": "application/json;charset=UTF-8", "User-Agent": UA["User-Agent"], "Referer": "https://freesis.kofia.or.kr/"})
                with urllib.request.urlopen(req, timeout=20) as r: d = json.loads(r.read().decode("utf-8")); break
            except Exception as ex:
                d = None; time.sleep(2 * (i + 1))
                if i == 2: netfail.record("https://freesis.kofia.or.kr/", ex, "금투협 증시자금")
        rows = [(f"{x['TMPV1'][:4]}-{x['TMPV1'][4:6]}-{x['TMPV1'][6:]}", x[col.upper()] * scale) for x in (d or {}).get("ds1", []) if x.get(col.upper()) is not None]
        return sorted(rows) or None
    except Exception: return None

def multpl(symbol):
    """multpl.com 의 현재 값 한 점(키 불필요). 페이지 메타 설명의 'Current ... is 5.80, a change of -0.02 from previous market close' 를 읽는다.
    과거 시계열은 받을 수 없어 (직전 값, 현재 값) 두 점만 돌려주고, 이력은 우리 DB(indicator_values)에 날마다 쌓인다. symbol = 페이지 이름."""
    import re
    t = _get(f"https://www.multpl.com/{urllib.parse.quote(symbol)}", ua={"User-Agent": "Mozilla/5.0"})
    try:
        x = re.search(r"Current[^\"]*? is (-?[\d.]+), a change of (-?[\d.]+)", t)
        v, ch = float(x.group(1)), float(x.group(2)); today = datetime.date.today()
        return [((today - datetime.timedelta(days=1)).isoformat(), round(v - ch, 4)), (today.isoformat(), v)]
    except Exception: return None

def multpl_history(symbol):
    """multpl.com 월별 표(…/table/by-month)에서 과거 월별 값. 이력 채우기 전용."""
    import re
    t = _get(f"https://www.multpl.com/{urllib.parse.quote(symbol)}/table/by-month", ua={"User-Agent": "Mozilla/5.0"})
    try:
        out = []
        for d, v in re.findall(r"<td[^>]*>\s*([A-Z][a-z]{2} \d{1,2}, \d{4})\s*</td>\s*<td[^>]*>[^\d\-<]*(?:<[^>]*>[^\d\-<]*)*([-\d.,]+)", t):
            out.append((datetime.datetime.strptime(d, "%b %d, %Y").date().isoformat(), float(v.replace(",", ""))))
        return sorted(out) or None
    except Exception: return None

def ishares(symbol):
    """BlackRock iShares 미국 ETF 상품 페이지에서 기본 밸류에이션(기본 priceBook) 1점과 기준일(asOfDate)을 읽는다.
    symbol 예: '239726/ishares-core-sp-500-etf:priceBook' (콜론 뒤 생략 시 priceBook)."""
    import html as H, re
    prod, _, key = symbol.partition(":")
    key = key or "priceBook"
    t = _get(f"https://www.ishares.com/us/products/{prod.lstrip('/')}",
             ua={"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"})
    if not t: return None
    try:
        m = re.search(rf'(?:&quot;|"){re.escape(key)}(?:&quot;|"):\{{.*?\}}', t)
        if not m: return None
        obj = json.loads("{" + H.unescape(m.group(0)) + "}")[key]
        v = float(str(obj["formattedValue"]).replace(",", ""))
        d = str(obj.get("asOfDate") or "")
        day = f"{d[:4]}-{d[4:6]}-{d[6:8]}" if re.fullmatch(r"\d{8}", d) else datetime.date.today().isoformat()
        return [(day, v)]
    except Exception: return None

def _krx_session():
    """KRX 정보데이터시스템(data.krx.co.kr) 로그인 세션. KRX_ID/KRX_PW 는 ~/.config/yt-watcher-later/env. 이미 로그인돼 있으면(CD011) 중복 로그인을 허용해 이어 간다."""
    import requests
    i, p = secret("KRX_ID"), secret("KRX_PW")
    if not (i and p): return None
    hubdata.install_krx()                       # 간격·하루 상한·차단 중지를 모든 프로젝트와 함께 지킨다
    s = requests.Session(); H = {"User-Agent": "Mozilla/5.0", "Referer": "https://data.krx.co.kr/contents/MDC/MDI/mdiLoader"}
    base = "https://data.krx.co.kr/contents/MDC/COMS/client/MDCCOMS001D1.cmd"
    s.get("https://data.krx.co.kr/contents/MDC/COMS/client/MDCCOMS001.cmd", headers=H, timeout=20)
    d = {"mbrNm": "", "telNo": "", "di": "", "certType": "", "mbrId": i, "pw": p}
    j = s.post(base, data=d, headers=H, timeout=20).json()
    if j.get("_error_code") == "CD011": j = s.post(base, data={**d, "skipDup": "Y"}, headers=H, timeout=20).json()
    if j.get("_error_code") != "CD001": return None
    s.headers.update(H); return s

def _krx_rows(s, bld, **kw):
    r = s.post("https://data.krx.co.kr/comm/bldAttendant/getJsonData.cmd", data={"bld": f"dbms/MDC/STAT/standard/{bld}", "locale": "ko_KR", "csvxls_isNo": "false", **kw}, timeout=40)
    return r.json().get("output") or []

def _n(x):
    try: return float(str(x).replace(",", ""))
    except Exception: return None

def _krx_point(s, symbol, day):
    """한 영업일 day(YYYYMMDD)의 시장 값. 휴장·자료 없음이면 None."""
    if symbol == "pbr":
        pb = {r["ISU_SRT_CD"]: _n(r["PBR"]) for r in _krx_rows(s, "MDCSTAT03501", searchType="1", mktId="STK", trdDd=day)}
        if not pb: return None
        cap = {}
        for r in _krx_rows(s, "MDCSTAT03701", searchType="1", mktId="STK", trdDd=day, isuCd=""):      # 시가총액 = 종가 × 상장주식수
            px, sh = _n(r["TDD_CLSPRC"]), _n(r["LIST_SHRS"])
            if px and sh: cap[r["ISU_SRT_CD"]] = px * sh
        num = sum(cap[k] for k, v in pb.items() if v and v > 0 and cap.get(k))
        den = sum(cap[k] / v for k, v in pb.items() if v and v > 0 and cap.get(k))
        return (f"{day[:4]}-{day[4:6]}-{day[6:]}", round(num / den, 4)) if den else None
    if symbol == "forn200":
        codes = {r["ISU_SRT_CD"] for r in _krx_rows(s, "MDCSTAT00601", indIdx="1", indIdx2="028", trdDd=day, money="1", share="1")}
        if not codes: return None
        a = b = 0.0
        for r in _krx_rows(s, "MDCSTAT03701", searchType="1", mktId="STK", trdDd=day, isuCd=""):
            if r["ISU_SRT_CD"] in codes:
                px, sh, fq = _n(r["TDD_CLSPRC"]), _n(r["LIST_SHRS"]), _n(r["FORN_HD_QTY"])
                if px and sh and fq is not None: a += fq * px; b += sh * px
        return (f"{day[:4]}-{day[4:6]}-{day[6:]}", round(a / b * 100, 3)) if b else None
    return None

def _krx_vkospi(s, days):
    """코스피200 변동성지수(VKOSPI) 일별 종가. 파생·기타지수 개별지수 시세(MDCSTAT01201, 지수 묶음 1 / 300)를 기간으로 한 번에 받는다."""
    end = datetime.date.today()
    r = s.post("https://data.krx.co.kr/comm/bldAttendant/getJsonData.cmd", timeout=40, data={
        "bld": "dbms/MDC/STAT/standard/MDCSTAT01201", "locale": "ko_KR", "csvxls_isNo": "false", "indTpCd": "1", "idxIndCd": "300",
        "strtDd": (end - datetime.timedelta(days=days)).strftime("%Y%m%d"), "endDd": end.strftime("%Y%m%d")})
    rows = [(x["TRD_DD"].replace("/", "-"), _n(x["CLSPRC_IDX"])) for x in r.json().get("output") or []]
    return sorted((d, v) for d, v in rows if v) or None

def krx(symbol):
    """KRX 정보데이터시스템(로그인) 에서 시장 단위 값을 계산한다. 최근 영업일 2개 점을 돌려준다.
    symbol = "pbr"     코스피 전체 PBR = Σ시가총액 ÷ Σ순자산(종목 PBR>0 인 것만, 순자산 = 시가총액÷PBR)
             "forn200" 코스피200 외국인 지분율(%) = Σ(외국인 보유주식×종가) ÷ Σ(상장주식×종가)
             "vkospi"  코스피200 변동성지수(최근 약 6개월 일별)"""
    try:
        s = _krx_session()
        if s is None: return None
        if symbol == "vkospi": return _krx_vkospi(s, 190)
        out, d = [], datetime.date.today()
        for _ in range(12):
            if len(out) == 2: break
            p = _krx_point(s, symbol, d.strftime("%Y%m%d")); d -= datetime.timedelta(days=1)
            if p: out.append(p)
        return sorted(out) or None
    except Exception: return None

def krx_history(symbol, months):
    """이력 채우기 전용: 최근 months 개월의 '월말(마지막 영업일)' 값. 하루 값마다 수천 종목을 받아야 해서 일별 대신 월말만 받는다."""
    try:
        s = _krx_session()
        if s is None: return None
        if symbol == "vkospi": return _krx_vkospi(s, min(months * 31, 700))
        out, today = [], datetime.date.today()
        for k in range(months):
            y, m = divmod(today.year * 12 + today.month - 1 - k, 12); m += 1
            d = min(datetime.date(y + (m == 12), m % 12 + 1, 1) - datetime.timedelta(days=1), today)       # 그 달 말일(이번 달이면 오늘)
            for _ in range(7):                                    # 말일이 휴장이면 직전 영업일
                p = _krx_point(s, symbol, d.strftime("%Y%m%d")); d -= datetime.timedelta(days=1)
                if p: out.append(p); break
        return sorted(out) or None
    except Exception: return None

# ── 스테이블코인 공급량 (DefiLlama, 키 불필요) ─────────────────────────────
LLAMA_ID = {"USDT": 1, "USDC": 2}

def llama(symbol, back=None):
    """symbol = "USDT+USDC" 처럼 + 로 묶은 스테이블코인의 일별 유통량 합계(단위: 10억 개 ≒ 10억 달러). 하나라도 못 받으면 None."""
    since = datetime.date.today() - datetime.timedelta(days=max(back or 0, 200))
    total = None
    try:
        for coin in symbol.split("+"):
            rows = json.loads(_get(f"https://stablecoins.llama.fi/stablecoincharts/all?stablecoin={LLAMA_ID[coin]}"))
            one = {}
            for r in rows:
                day = datetime.datetime.fromtimestamp(int(r["date"]), datetime.timezone.utc).date()
                if day >= since: one[day.isoformat()] = r["totalCirculating"]["peggedUSD"] / 1e9
            total = one if total is None else {d: total[d] + one[d] for d in total.keys() & one.keys()}
        return sorted(total.items()) or None
    except Exception: return None

# ── 브라질 (중앙은행 SGS · 재무부 국채 가격표, 키 불필요) ─────────────────
def bcb(symbol, back=None):
    """브라질 중앙은행 SGS. symbol = 계열 번호. 432 = 기준금리(Selic 목표, 일간), 13522 = 소비자물가(IPCA) 최근 12개월 상승률(월간, 날짜는 해당 월 1일)."""
    today = datetime.date.today(); start = today - datetime.timedelta(days=max(back or 0, 1100))
    t = _get(f"https://api.bcb.gov.br/dados/serie/bcdata.sgs.{int(symbol)}/dados?formato=json&dataInicial={start:%d/%m/%Y}&dataFinal={today:%d/%m/%Y}")
    try:
        rows = sorted((datetime.datetime.strptime(x["data"], "%d/%m/%Y").date().isoformat(), float(x["valor"])) for x in json.loads(t))
        return [(d, v) for d, v in rows if d <= today.isoformat()] or None          # 기준금리는 다음 회의일까지 미래 날짜가 붙어 올 수 있다
    except Exception: return None

TESOURO_CSV = ("https://www.tesourotransparente.gov.br/ckan/dataset/df56aa42-484a-4a59-8184-7676580c81e3/resource/"
               "796d2059-14e9-44e3-80c9-2d9e30b405c1/download/PrecoTaxaTesouroDireto.csv")

def tesouro(symbol, back=None):
    """브라질 재무부 Tesouro Direto 의 고정금리 이자지급 국채(NTN-F) 매수 금리(%). symbol = 목표 만기(년).
    날짜마다 남은 만기가 목표에 가장 가까운 채권을 고른다(7년 미만만 있는 날은 건너뜀). 채권이 바뀌는 날 작은 단차가 생길 수 있다."""
    try:
        want = float(symbol) * 365.25
        since = datetime.date.today() - datetime.timedelta(days=max(back or 0, 200))
        with urllib.request.urlopen(urllib.request.Request(TESOURO_CSV, headers=UA), timeout=120) as r: text = r.read().decode("latin-1")
        day = lambda s: datetime.datetime.strptime(s, "%d/%m/%Y").date()
        best = {}
        for row in csv.reader(io.StringIO(text), delimiter=";"):
            if row[0] != "Tesouro Prefixado com Juros Semestrais": continue
            base = day(row[2])
            if base < since: continue
            left = (day(row[1]) - base).days; v = float(row[3].replace(",", "."))
            if left >= 7 * 365 and v > 0 and (base not in best or abs(left - want) < best[base][0]): best[base] = (abs(left - want), v)
        return sorted((d.isoformat(), v) for d, (_, v) in best.items()) or None
    except Exception: return None

SOURCES = ("yahoo", "fred", "kofia", "multpl", "ishares", "ecos", "rone", "krx", "sec", "llama", "bcb", "tesouro")           # 자동으로 값을 받을 수 있는 출처

def fetch(source, symbol, back=None):
    """back: 며칠 전까지의 이력을 받을지(1회성 이력 채우기). 없으면 평소처럼 최근 값만."""
    if source == "yahoo": return yahoo(symbol, back)
    if source == "fred": return fred(symbol, back)
    if source == "kofia": return kofia(symbol, back)
    if source == "llama": return llama(symbol, back)
    if source == "bcb": return bcb(symbol, back)
    if source == "tesouro": return tesouro(symbol, back)
    if source == "ecos": return ecos(symbol, back)
    if source == "rone": return rone(symbol, back)
    if source == "sec": return sec(symbol, back)
    if source == "multpl": return (multpl_history(symbol) if back else None) or multpl(symbol)
    if source == "ishares": return ishares(symbol)
    if source == "krx": return (krx_history(symbol, back // 30) if back else None) or krx(symbol)
    return None
