"""'연체율' 사례의 장별 그래프와 계산 설명. 숫자는 DB(delinq_series)에서 그때그때 계산한다."""
from html import escape as e
import delinq_calc as C
import delinq_charts as G


def _t(head, rows):
    return "<div class=wide><table><tr>" + "".join(f"<th>{h}</th>" for h in head) + "</tr>" + "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows) + "</table></div>"


def _q(s): return C.fill_monthly(C.quarterly(s))


# ── 1장 ──
def now_graphs(D):
    rec = D["us_rec"]
    us = (G.chart("[미국] 은행 연체율 — 전체·신용카드·소비자대출·주택담보 (%)", [("전체", D["us_all"]), ("신용카드", D["us_card"]), ("소비자대출", D["us_cons"]), ("주택담보", D["us_mort"])], rec)
          + G.chart("[미국] 은행 연체율 — 전체·기업대출·상업용 부동산 (%)", [("전체", D["us_all"]), ("기업대출", D["us_biz"]), ("상업용 부동산", D["us_cre"])], rec))
    kr = G.chart("[한국] 은행 대출 연체율 — 기업·가계·카드 (월간, %)", [("기업", D["kr_biz"]), ("가계", D["kr_house"]), ("카드", D["kr_card"])], since="2005-01-01")
    each = [("us_all", "[미국] 은행 전체"), ("us_card", "[미국] 신용카드"), ("us_cons", "[미국] 소비자대출"), ("us_mort", "[미국] 주택담보"), ("us_cre", "[미국] 상업용 부동산"),
            ("us_biz", "[미국] 기업대출"), ("kr_biz", "[한국] 은행 기업대출"), ("kr_house", "[한국] 은행 가계대출"), ("kr_card", "[한국] 은행 카드대출")]
    return ("<h3>표의 값을 시간에 따라</h3>" + us + kr + "<h3>항목마다 — 중앙값·평균·최고값 선</h3>"
            + G.grid([G.stats_chart(f"{t} 연체율 (%)", t.split("] ")[1], D[s], D["us_rec"] if s.startswith("us") else None) for s, t in each]))


# ── 3장 ──
def phenomena_graphs(D):
    rec = D["us_rec"]
    return ("<h3>시계열로 보기</h3>" + T_NOTE()
            + G.chart("[미국] 가계 부채 중 90일 이상 연체 잔액 비율 — 대출 종류별 (%, 뉴욕 연준)", [("신용카드", D["ny90_cc"]), ("자동차", D["ny90_auto"]), ("주택담보", D["ny90_mort"]), ("학자금", D["ny90_student"])], rec, since="2003-01-01",
                      note="학자금은 2020~2024년 상환 유예 때문에 비정상적으로 낮았습니다.")
            + G.chart("[미국] 새로 90일 이상 연체로 넘어간 비율 (%, 4분기 합, 뉴욕 연준)", [("신용카드", D["nyflow_cc"]), ("자동차", D["nyflow_auto"]), ("주택담보", D["nyflow_mort"])], rec, since="2003-01-01")
            + G.chart("[미국] 양극화 ① 신용카드 연체율 — 작은 은행 대 상위 100대 은행 (%)", [("상위 100대 밖 은행", D["us_card_small"]), ("상위 100대 은행", D["us_card_big"])], rec, since="1991-01-01",
                      note="작은 은행의 카드 고객에 신용이 약한 사람이 더 많은 것으로 알려져 있습니다(제 해석).")
            + G.chart("[미국] 양극화 ② 카드 90일 이상 연체 전환 — 18~29세 대 60~69세 (%, 뉴욕 연준)", [("18~29세", D["nyage_young"]), ("60~69세", D["nyage_old"])], rec, since="2000-01-01")
            + G.chart("[한국] 어음부도율 (%) — 기업의 급한 자금난", [("어음부도율", D["kr_dishonor"])], since="2000-01-01", digits=2))


def T_NOTE():
    import delinq_text as T
    return T.PHENOMENA_GRAPH_NOTE


# ── 4장 ──
def gap(a, b):
    return {k: a[k] - b[k] for k in a if k in b}


def rate_graphs(D):
    rec = D["us_rec"]
    return ("<h3>대출금리 시계열</h3>"
            + G.chart("[미국] 대출금리 — 신용카드·개인대출·주택담보·우대금리 (%)", [("신용카드", D["us_card_apr"]), ("개인대출 24개월", D["us_pl_rate"]), ("주택담보 30년", D["us_mort_rate"]), ("우대금리", D["us_prime"])], rec)
            + G.chart("[한국] 은행 대출금리 — 가계·일반신용·주택담보·중소기업 (신규취급액, %)", [("가계", D["kr_r_house"]), ("일반신용", D["kr_r_credit"]), ("주택담보", D["kr_r_mort"]), ("중소기업", D["kr_r_sme"])], since="2001-01-01")
            + G.chart("[한국] 은행과 저축은행의 가계대출 금리 (%) — 격차가 취약층의 부담", [("은행 가계", D["kr_r_house"]), ("저축은행 가계자금", D["kr_r_sbh"])], since="2010-01-01")
            + G.chart("[한국·미국 공통] 취약층이 더 내는 금리 (%p)", [("한국: 저축은행 가계 − 은행 가계", gap(D["kr_r_sbh"], D["kr_r_house"])), ("미국: 카드 금리 − 우대금리", gap(C.quarterly(D["us_card_apr"]), C.quarterly(D["us_prime"])))], since="2010-01-01",
                      note="두 나라에 같은 상품의 통계는 없습니다. '취약한 차주가 주로 쓰는 금리 − 기준이 되는 금리'라는 같은 생각으로 맞춘 것이라 크기를 곧바로 비교하기보다 <b>각 선의 방향</b>을 보세요."))


ITEMS_US = [("[미국] 은행 전체 연체율", "us_all", True), ("[미국] 신용카드 연체율", "us_card", True), ("[미국] 새로 30일+ 연체(가계)", "nyearly_all", True), ("[미국] 신용카드 금리", "us_card_apr", True), ("[미국] 30년 주택담보 금리", "us_mort_rate", False)]
ITEMS_KR = [("[한국] 은행 기업 연체율", "kr_biz", False), ("[한국] 은행 가계 연체율", "kr_house", False), ("[한국] 가계대출 금리", "kr_r_house", False), ("[한국] 중소기업대출 금리", "kr_r_sme", False)]


def cross_rows(D):
    rows, got = [], {}
    sp, ko = C.pct_change(D["spx"], 12), C.pct_change(D["kospi"], 12)
    for items, ret, stock in ((ITEMS_US, sp, "S&P500"), (ITEMS_KR, ko, "코스피")):
        for name, sid, quarterly in items:
            s = _q(D[sid]) if quarterly else D[sid]
            c = C.cross(C.change(s, 12), ret)
            if not c: continue
            b = C.strongest(c); got[sid] = (c, b)
            who = "같은 때" if b == 0 else f"항목이 {b}개월 먼저" if b > 0 else f"<b>주가가 {-b}개월 먼저</b>"
            if abs(c[b]) < .25: who += " <span class=meta>(약함)</span>"
            rows.append([f"{name} ↔ {stock}", f"{c.get(6, 0):+.2f}", f"{c.get(0, 0):+.2f}", f"{c.get(-6, 0):+.2f}", f"{c[b]:+.2f}", who])
    return rows, got


def stock_compare(D):
    rec = D["us_rec"]
    rows, _ = cross_rows(D)
    def pair(title, series, stock_name, stock, since, rec_=None, digits=1):
        return G.panels(title, [dict(label=" · ".join(n for n, _ in series) + " (%)", series=series, h=150), dict(label=f"{stock_name} (로그 눈금)", series=[(stock_name, stock)], log=True, h=130)], rec_, since, digits=digits)
    return ("<h3>주가와 나란히 비교 — 표</h3>" + _t(["항목 1년 변화 ↔ 주가 1년 수익률", "항목이 6개월 먼저", "같은 때", "주가가 6개월 먼저", "가장 큰 상관", "누가 먼저"], rows)
            + "<p class=meta>상관(-1~+1). 음수 = 항목이 오를 때 주가 수익률이 낮았음. 발표 지연은 넣지 않은 '경제의 시간' 기준이라, 실제로 알 수 있는 때는 연체율이 몇 달 더 늦습니다. 겹치는 표본이라 크기를 정밀하게 읽지 마세요.</p>"
            "<h3>주가와 나란히 비교 — 그래프 (위아래 같은 시간축)</h3>"
            + pair("[미국] 연체율과 S&P500", [("은행 전체 연체율", D["us_all"]), ("신용카드 연체율", D["us_card"])], "S&P500", D["spx"], "1991-01-01", rec)
            + pair("[미국] 대출금리와 S&P500", [("신용카드 금리", D["us_card_apr"]), ("30년 주택담보 금리", D["us_mort_rate"])], "S&P500", D["spx"], "1995-01-01", rec)
            + pair("[한국] 은행 연체율과 코스피", [("기업 연체율", D["kr_biz"]), ("가계 연체율", D["kr_house"])], "코스피", D["kospi"], "2005-05-01")
            + pair("[한국] 대출금리와 코스피", [("가계대출 금리", D["kr_r_house"]), ("중소기업대출 금리", D["kr_r_sme"])], "코스피", D["kospi"], "2001-01-01"))


# ── 5장 ──
def effect_graphs(D):
    rec = D["us_rec"]
    return (G.chart("[미국] 연체율과 대손상각률 (%) — 연체가 손실로", [("은행 전체 연체율", D["us_all"]), ("대손상각률", D["us_chargeoff"])], rec)
            + G.chart("[미국] 은행 대출태도 — 대·중견기업 대출 기준 강화 순비율 (%)", [("강화 − 완화", D["us_sloos"])], rec, since="1990-01-01", zero=True, digits=0)
            + G.chart("[미국] 실업률과 연체율 (%) — 고용 악화와 맞물림", [("실업률", D["us_unrate"]), ("은행 전체 연체율", D["us_all"])], rec))


# ── 7장 ──
def lag_answer(D):
    s = _q(D["us_all"])
    c = C.cross(C.change(s, 12), C.pct_change(D["spx"], 12)); b = C.strongest(c)
    sig = C.available(C.fill_monthly(C.change(D["us_all"], 12)), C.PUB_LAG)
    fwd = C.lead_test(sig, D["spx"], "2008-01-01")
    parts = {lab: C.on_off({k: v for k, v in sig.items() if a <= k <= z}, D["spx"], lambda v: v >= .25) for lab, a, z in (("전체", "1900", "2100"), ("2007년까지", "1900", "2007-12-01"), ("2008년부터", "2008-01-01", "2100"))}
    rows = [[lab, f"{x[0]}개월", f"{x[1]:+.1f}% / {x[2]:.0f}%", f"{x[3]:+.1f}% / {x[4]:.0f}%"] for lab, x in parts.items() if x]
    ydiff = C.change(D["us_all"], 12)
    return ("<section class='card key'><h3>질문: 연체율은 주가에 영향이 매우 적은가? 주가보다 늦은 지표인가?</h3>"
            f"<p><b>① 시간 순서로는 늦은(후행에 가까운) 지표입니다.</b> 연체율의 1년 변화는 <b>주가가 {-b}개월 먼저</b> 움직인 것과 가장 크게 맞았습니다(상관 {c[b]:+.2f}, 같은 때 {c.get(0, 0):+.2f}, 연체가 6개월 먼저 {c.get(6, 0):+.2f}). 발표가 분기 끝에서 두 달 뒤라 실제로는 더 늦게 압니다.</p>"
            f"<p><b>② 평균적으로 주가를 미리 알려 주는 힘은 거의 없었습니다.</b> 발표된 연체율의 1년 변화와 이후 12개월 S&P500 수익률의 상관은 {fwd[0]:+.2f} 입니다(2007년까지 {fwd[1]:+.2f}, 2008년부터 {fwd[2]:+.2f}).</p>"
            "<p><b>③ 그렇다고 영향이 없다고 보면 안 됩니다.</b> '1년 새 0.25%p 이상 올랐다'는 발표가 나온 달들은 이후가 뚜렷이 나빴고, 두 기간 모두 방향이 같았습니다. 늦지만 <b>'나빠지고 있음을 확인해 주는' 신호</b>로 값이 있습니다.</p>"
            + _t(["기간", "켜진 달 수", "켜졌을 때 이후 12개월 평균 / 하락 비율", "꺼졌을 때 평균 / 하락 비율"], rows)
            + "<p class=meta>겹치는 월별 표본이라 서로 다른 사건 수는 훨씬 적습니다(분기 묶음 6번 안팎). 앞서는 신호를 찾으려면 8장을 보세요.</p></section>"
            + G.panels("[미국] 연체율의 1년 변화와 S&P500", [dict(label="은행 전체 연체율 1년 변화 (%p) — 0 위면 오르는 중", series=[("연체율 1년 변화", ydiff)], zero=True, h=150, hlines=[(.25, "+0.25%p", 0)]),
                                                     dict(label="S&P500 (로그 눈금)", series=[("S&P500", D["spx"])], log=True, h=130)], D["us_rec"], "1986-01-01"))


# ── 8장: 주가에 앞서는 것 ──
def _candidates(D):
    """(이름, 왜, 발표 시점 기준 신호, 켜짐 조건, 조건 글, 지금 값 글)"""
    av = C.available
    return [
        ("은행 대출태도(SLOOS)", "은행이 문을 닫기 시작하면 차환이 막혀 나중에 연체가 납니다", av(_q(D["us_sloos"]), 2), lambda v: v > 20, "강화 순비율 > 20%", D["us_sloos"], "%"),
        ("회사채(Baa) 금리차 6개월 변화", "시장이 부도 위험을 매일 새로 매깁니다", av(C.change(D["us_baa"], 6), 1), lambda v: v >= .3, "6개월 새 +0.3%p 이상", C.change(D["us_baa"], 6), "%p"),
        ("금융여건지수(NFCI)", "금리·신용·레버리지를 합친 조임의 정도", av(D["us_nfci"], 1), lambda v: v > 0, "0 보다 큼(긴축)", D["us_nfci"], ""),
        ("건축허가 1년 변화", "집과 신용에 가장 먼저 반응하는 실물", av(C.pct_change(D["us_permit"], 12), 1), lambda v: v <= -10, "1년 새 −10% 이하", C.pct_change(D["us_permit"], 12), "%"),
    ]


def _count(D):
    S = _candidates(D)
    months = set.intersection(*[set(x[2]) for x in S])
    return {m: sum(x[3](x[2][m]) for x in S) for m in months}


SPLITS = (("전체", "1900", "2100"), ("2007년까지", "1900", "2007-12-01"), ("2008년부터", "2008-01-01", "2100"))


def _onoff_cells(sig, stock, hit, split=SPLITS):
    out = []
    for _, a, z in split:
        r = C.on_off({k: v for k, v in sig.items() if a <= k <= z}, stock, hit)
        out.append("-" if not r else f"{r[1]:+.1f}% / {r[2]:.0f}%<br><span class=meta>꺼짐 {r[3]:+.1f}% / {r[4]:.0f}% · 켜짐 {r[0]}개월</span>")
    return out


def leading(D):
    sp = D["spx"]
    cands = _candidates(D)
    rows = [[f"<b>{n}</b><br><span class=meta>{why}</span>", cond] + _onoff_cells(sig, sp, hit) for n, why, sig, hit, cond, _, _ in cands]
    delinq = C.available(C.fill_monthly(C.change(D["us_all"], 12)), C.PUB_LAG)
    rows.append(["<b>(비교) 은행 연체율 1년 변화</b><br><span class=meta>발표 지연 5개월 반영</span>", "+0.25%p 이상"] + _onoff_cells(delinq, sp, lambda v: v >= .25))
    count = _count(D)
    combo = [[f"<b>4개 중 {th}개 이상</b>"] + _onoff_cells(count, sp, lambda v, th=th: v >= th) for th in (1, 2, 3)]
    now_on = [(n, hit(sig[max(sig)]), raw[max(raw)], unit, max(raw)) for n, _, sig, hit, _, raw, unit in cands]
    now_rows = [[n, f"{v:,.2f}{u} <span class=meta>({k[:7]})</span>", "⚠️ 켜짐" if on else "꺼짐"] for n, on, v, u, k in now_on]
    # 선후 관계
    spy = C.pct_change(sp, 12)
    lead_rows = []
    for n, s in (("은행 대출태도", C.change(_q(D["us_sloos"]), 12)), ("장단기 금리차(10년−3개월)", C.change(D["us_curve"], 12)), ("Baa 금리차", C.change(D["us_baa"], 12)),
                 ("금융여건지수", C.change(D["us_nfci"], 12)), ("건축허가", C.pct_change(D["us_permit"], 12)), ("소비자심리", C.pct_change(D["us_sent"], 12)),
                 ("신규 실업수당 청구", C.pct_change(D["us_claims"], 12)), ("은행 연체율", C.change(_q(D["us_all"]), 12))):
        c = C.cross(s, spy); b = C.strongest(c)
        lead_rows.append([n, f"{c.get(12, 0):+.2f}", f"{c.get(6, 0):+.2f}", f"{c.get(0, 0):+.2f}", f"{c.get(-6, 0):+.2f}", "같은 때" if b == 0 else f"지표가 {b}개월 먼저" if b > 0 else f"주가가 {-b}개월 먼저"])
    spread = gap(D["kr_aa"], D["kr_gov3"])
    kr = []
    for n, s in (("신용스프레드(AA-−국고3년) 6개월 변화", C.available(C.change(spread, 6), 1)), ("기준금리 1년 변화", C.available(C.change(D["kr_rate"], 12), 1)),
                 ("뉴스심리지수", C.available(D["kr_news"], 1)), ("가계대출 금리 1년 변화", C.available(C.change(D["kr_r_house"], 12), 2)),
                 ("미국 장단기 금리차", C.available(D["us_curve"], 1)), ("은행 기업 연체율 1년 변화", C.available(C.change(D["kr_biz"], 12), 2))):
        a, b, c, m = C.lead_test(s, D["kospi"], "2015-01-01")
        f = lambda v: "-" if v is None else f"{v:+.2f}"
        same = b is not None and c is not None and b * c > 0 and min(abs(b), abs(c)) >= .1
        kr.append([n, f(a), f(b), f(c), ("경고 방향으로 일관(높으면 이후 약함)" if b < 0 else "반대 방향으로 일관(높으면 이후 강함)") if same else "뒤집히거나 약함"])
    cnt_series = {k: v for k, v in count.items() if k <= max(sp)}
    graphs = G.panels("[미국] 경고 4개 중 켜진 수와 S&P500", [dict(label="켜진 경고 수 (발표를 알 수 있는 달 기준)", series=[("켜진 수", cnt_series)], h=110, hlines=[(3, "3개 이상", 0)]),
                                                      dict(label="S&P500 (로그 눈금)", series=[("S&P500", sp)], log=True, h=140)], D["us_rec"], "1991-01-01", digits=0)
    for n, _, _, _, cond, raw, unit in cands:
        thr = {"은행 대출태도(SLOOS)": 20, "회사채(Baa) 금리차 6개월 변화": .3, "금융여건지수(NFCI)": 0, "건축허가 1년 변화": -10}[n]
        graphs += G.panels(f"[미국] {n}와 S&P500", [dict(label=f"{n} ({unit or '지수'}) · 경고: {cond}", series=[(n, raw)], zero=True, h=130, hlines=[(thr, "경고선", 0)]),
                                                 dict(label="S&P500 (로그 눈금)", series=[("S&P500", sp)], log=True, h=120)], D["us_rec"], "1991-01-01")
    graphs += G.panels("[한국] 신용스프레드·기준금리 변화와 코스피", [dict(label="AA- 회사채 − 국고채 3년 (%p)와 기준금리 1년 변화 (%p)", series=[("신용스프레드", spread), ("기준금리 1년 변화", C.change(D["kr_rate"], 12))], zero=True, h=150),
                                                       dict(label="코스피 (로그 눈금)", series=[("코스피", D["kospi"])], log=True, h=130)], None, "2000-01-01")
    return ("<section class='card key'><h3>답: 연체 관련해서 주가에 확실히 앞서는 '하나의' 지표는 우리 자료에서 찾지 못했습니다</h3>"
            "<ul><li>흔히 앞선다고 하는 지표(대출태도·회사채 금리차·실업수당·금리차)는 <b>2008년 전후로 관계가 약해지거나 뒤집혔습니다.</b></li>"
            "<li>대신 <b>신용 쪽 경고 4개 중 3개 이상이 한꺼번에 켜진 때</b>는 두 기간 모두에서 이후 12개월이 나빴습니다. 다만 드물게 켜졌고, <b>결과를 본 뒤 고른 조합</b>이라 앞으로도 맞는다고 할 수 없습니다.</li>"
            "<li>이 지표들이 연체율보다 낫다는 점은 <b>더 빨리 알 수 있다</b>는 것입니다(1~2개월 대 5개월).</li></ul></section>"
            "<h3>앞서는 후보를 켜짐/꺼짐으로 시험 — 이후 12개월 S&P500 평균 수익률 / 하락한 비율</h3>" + _t(["후보", "경고 조건", "전체", "2007년까지", "2008년부터"], rows)
            + "<h3>겹쳐서 보기</h3>" + _t(["경고 수", "전체", "2007년까지", "2008년부터"], combo)
            + "<p class=meta>2개 이상은 2008년 이후에는 차이가 없었습니다. NFCI 는 과거 값이 개정되는 지수라 당시 본 값과 다를 수 있습니다.</p>"
            + f"<h3>지금 — 4개 중 {sum(x[1] for x in now_on)}개 켜짐</h3>" + _t(["후보", "지금 값", "상태"], now_rows)
            + "<h3>시간 순서 (1년 변화 ↔ S&P500 1년 수익률의 상관)</h3>" + _t(["지표", "12개월 먼저", "6개월 먼저", "같은 때", "주가가 6개월 먼저", "가장 크게 맞는 곳"], lead_rows)
            + "<h3>한국 — 발표 시점 값과 이후 12개월 코스피의 상관</h3>" + _t(["후보", "전체", "2014년까지", "2015년부터", "판정"], kr)
            + "<p class=meta>한국의 선행지수 순환변동치는 상관이 크게 나오지만, 나중의 자료까지 써서 추세를 다시 계산하는 지수라 당시에는 알 수 없었던 값이 섞여 제외했습니다. 한국의 은행 연체율 상승은 오히려 이후 코스피가 좋았던 때가 많아 매도 신호로 쓰기 어렵습니다.</p>"
            + "<h3>그래프</h3>" + graphs)


def combo_status(D):
    cands = _candidates(D); n = sum(hit(sig[max(sig)]) for _, _, sig, hit, *_ in cands)
    return f"<p><b>앞서 보는 보조 신호(8장):</b> 신용 경고 4개 중 <b>{n}개</b> 켜짐" + (" — 3개 이상이면 위 단계와 상관없이 한 단계 올려 대비하는 것을 권합니다(제 의견)." if n < 3 else " — <b>⚠️ 3개 이상입니다. 한 단계 올려 대비하세요(제 의견).</b>") + "</p>"


# ── 9장 ──
def history_graphs(D):
    return (G.panels("[한국] 은행 연체율(연간 1998년부터)과 코스피", [dict(label="연체율 (%)", series=[("기업", D["kr_biz_y"]), ("가계", D["kr_house_y"])], h=160), dict(label="코스피 (로그 눈금)", series=[("코스피", D["kospi"])], log=True, h=130)], None, "1998-01-01")
            + G.panels("[한국] 어음부도율과 코스피 — 1997~1998년", [dict(label="어음부도율 (%)", series=[("어음부도율", D["kr_dishonor"])], h=140), dict(label="코스피 (로그 눈금)", series=[("코스피", D["kospi"])], log=True, h=120)], None, "1996-12-01", digits=2))


# ── 11장 ──
SECTORS_US = [("S&P500", "spx"), ("경기소비재(XLY)", "s_xly"), ("필수소비재(XLP)", "s_xlp"), ("금융(XLF)", "s_xlf"), ("Capital One(카드)", "s_cof"), ("Ally(자동차대출)", "s_ally"), ("CarMax(중고차)", "s_kmx"), ("Dollar General(저가 유통)", "s_dg")]
SECTORS_KR = [("코스피", "kospi"), ("삼성카드", "s_krcard"), ("KODEX 은행", "s_krbank"), ("KODEX 건설", "s_krbuild"), ("KODEX 증권", "s_krsec"), ("이마트", "s_emart")]


def _ret(s, a, b): return (s[b] / s[a] - 1) * 100 if a in s and b in s else None


def sector_block(D):
    def tbl(items, windows):
        rows = [[n] + ["-" if _ret(D[s], a, b) is None else f"{_ret(D[s], a, b):+.0f}%" for _, a, b in windows] for n, s in items]
        return _t(["대상"] + [f"{lab}<br><span class=meta>{a[:7]}~{b[:7]}</span>" for lab, a, b in windows], rows)
    def rel(title, names, a, b):
        return G.chart(title, [(n, G.rebased(D[s], a, b)) for n, s in names], D["us_rec"] if names[0][1] == "spx" else None, since=a, digits=0, hlines=[(100, "시작 = 100")])
    now = max(D["spx"])
    return ("<h3>실제로 어땠나 — 연체가 크게 오른 두 번의 구간 (월말 주가)</h3>"
            + tbl(SECTORS_US, [("금융위기", "2006-01-01", "2009-04-01"), ("카드 연체 상승기", "2021-07-01", "2024-04-01")])
            + tbl(SECTORS_KR, [("금융위기", "2007-06-01", "2009-02-01"), ("기업 연체 상승기", "2021-09-01", "2025-05-01")])
            + "<p class=meta>'-'는 그때 상장돼 있지 않았거나 자료가 없는 것. 배당은 반영하지 않았습니다. 같은 구간에 업종마다 다른 이유(개별 회사 사정 포함)가 섞여 있습니다.</p>"
            + rel("[미국] 금융위기 때 — 업종 ETF (2006-01 = 100)", [("S&P500", "spx"), ("경기소비재", "s_xly"), ("필수소비재", "s_xlp"), ("금융", "s_xlf")], "2006-01-01", "2010-12-01")
            + rel("[미국] 2021년 이후 — 취약층에 닿는 회사 (2021-07 = 100)", [("S&P500", "spx"), ("Capital One", "s_cof"), ("CarMax", "s_kmx"), ("Dollar General", "s_dg")], "2021-07-01", now)
            + rel("[한국] 2021년 이후 (2021-09 = 100)", [("코스피", "kospi"), ("삼성카드", "s_krcard"), ("KODEX 은행", "s_krbank"), ("이마트", "s_emart")], "2021-09-01", max(D["kospi"]))
            + rel("[한국] 2021년 이후 — 건설·증권 (2021-09 = 100)", [("코스피", "kospi"), ("KODEX 건설", "s_krbuild"), ("KODEX 증권", "s_krsec")], "2021-09-01", max(D["kospi"])))


# ── 12장 ──
def companion_graphs(D):
    q = _q
    return ("<h3>한 그래프에 겹쳐 보기</h3>"
            + G.zchart("[미국] 연체율 · 연체를 키우는 금리 · 같이 볼 지표 · 주가", [("은행 연체율", q(D["us_all"]), "%"), ("카드 연체율", q(D["us_card"]), "%"), ("카드 금리", q(C.quarterly(D["us_card_apr"])), "%"), ("실업률", D["us_unrate"], "%"),
                                                              ("대출태도", q(D["us_sloos"]), "%"), ("Baa 금리차", D["us_baa"], "%p"), ("장단기 금리차", D["us_curve"], "%p"), ("S&P500 1년 수익률", C.pct_change(D["spx"], 12), "%")], D["us_rec"], "2000-01-01")
            + G.zchart("[한국] 연체율 · 연체를 키우는 금리 · 같이 볼 지표 · 주가", [("기업 연체율", D["kr_biz"], "%"), ("가계 연체율", D["kr_house"], "%"), ("가계대출 금리", D["kr_r_house"], "%"), ("기준금리", D["kr_rate"], "%"),
                                                              ("가계신용 1년 증가", q(C.pct_change(D["kr_credit"], 12)), "%"), ("아파트값 1년 변화", C.pct_change(D["kr_apt"], 12), "%"), ("신용스프레드", gap(D["kr_aa"], D["kr_gov3"]), "%p"), ("코스피 1년 수익률", C.pct_change(D["kospi"], 12), "%")], None, "2005-05-01"))
