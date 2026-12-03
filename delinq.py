"""지표 연결 사례 '연체율 상승 시 대책'(reports/linkage_delinquency.html). linkage.build 가 부른다.

숫자·그래프·과거 구간 비교는 DB(delinq_series)로 만들 때마다 다시 계산한다(delinq_calc.py).
조사 글(원인·현상·전문가 의견)은 delinq_text.py 에 근거 링크와 함께 적어 두었다(조사일 기준의 값)."""
import datetime, math
from html import escape as e
import delinq_calc as C
import delinq_charts as G
import delinq_sections as X
import delinq_text as T

CODE = ["linkage_data.py", "delinq.py", "delinq_sections.py", "delinq_charts.py", "delinq_text.py", "delinq_calc.py", "delinq_data.py", "delinq_fetch.py", "chartlegend.py"]

CSS = G.CSS + """<style>.dq h2{font-size:19px;color:var(--fg);margin:32px 0 6px;padding-bottom:4px;border-bottom:2px solid var(--ac)}.dq h3{font-size:15.5px;margin:16px 0 4px}
.dq .wide{overflow-x:auto}.dq td.r{text-align:right;white-space:nowrap}.dq .toc a{display:inline-block;margin:0 10px 4px 0}.dq .key{border-left:4px solid var(--ac)}.dq .warn{border-left:4px solid #d9822b}.dq li{margin:4px 0}</style>"""


def fmt(v, d=2): return G.fmt(v, d)


def ym(k): return k[:7]


def table(head, rows):
    return "<div class=wide><table><tr>" + "".join(f"<th>{h}</th>" for h in head) + "</tr>" + "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows) + "</table></div>"


def diff(s, k, n=12):
    p = C.add(k, -n)
    return s[k] - s[p] if p in s else None


def light(pct):
    return "🔴 위쪽 10%" if pct >= 90 else "🟡 위쪽 25%" if pct >= 75 else "🟢 그 아래"


NOW_ROWS = [("us_all", "미국 은행 전체", "분기"), ("us_card", "미국 신용카드", "분기"), ("us_cons", "미국 소비자대출", "분기"), ("us_mort", "미국 주택담보", "분기"),
            ("us_cre", "미국 상업용 부동산", "분기"), ("us_biz", "미국 기업대출", "분기"), ("kr_biz", "한국 은행 기업대출", "월"), ("kr_house", "한국 은행 가계대출", "월"), ("kr_card", "한국 은행 카드대출", "월")]


def now_table(D):
    rows = []
    for sid, name, freq in NOW_ROWS:
        s = D[sid]; k = max(s); y = diff(s, k); pct = C.percentile(s, s[k])
        rows.append([name, f"<b>{s[k]:.2f}%</b> <span class=meta>{ym(k)}</span>", "-" if y is None else f"{'▲' if y > 0.005 else '▼' if y < -0.005 else '▬'} {y:+.2f}%p",
                     f"{pct:.0f}%", light(pct), f"{C.quantile(s, .5):.1f} / {C.quantile(s, .75):.1f} / {C.quantile(s, .9):.1f}", f"{ym(min(s))}부터"])
    return table(["대상", "최신 값", "1년 새 변화", "과거 중 위치<sup>*</sup>", "판정<sup>*</sup>", "중앙값 / 상위25% / 상위10% 선(%)", "자료"], rows)


def effects(D):
    peak = lambda s, a="2007-01-01", b="2012-12-01": max(((v, k) for k, v in D[s].items() if a <= k <= b))
    c, cr, u, sl = peak("us_chargeoff"), peak("us_all"), peak("us_unrate"), peak("us_sloos")
    return (f"<ol><li><b>은행 손실:</b> 연체가 손실로 확정된다. 금융위기 때 대손상각률은 {ym(c[1])}에 {c[0]:.2f}%까지 올랐다(지금 {D['us_chargeoff'][max(D['us_chargeoff'])]:.2f}%).</li>"
            f"<li><b>대출 조이기:</b> 은행이 기준을 강화한다. 대출태도 설문의 강화 순비율은 {ym(sl[1])}에 {sl[0]:.0f}%였다(지금 {D['us_sloos'][max(D['us_sloos'])]:.1f}%).</li>"
            "<li><b>소비·투자 감소:</b> 돈을 못 빌리는 가계·기업이 지출과 투자를 줄인다.</li>"
            f"<li><b>고용 악화:</b> 실업이 늘고 다시 연체가 는다. 연체율 정점 {cr[0]:.2f}%({ym(cr[1])}) 무렵 실업률 정점은 {u[0]:.1f}%({ym(u[1])})였다.</li>"
            "<li><b>자산 가격:</b> 담보(집·상가) 매물이 늘어 값이 내리고, 담보 가치가 줄어 대출이 더 막힌다.</li></ol>")


def episode_table(D):
    notes = {"1990-08-01": "S&L·상업용 부동산 부실", "2001-04-01": "IT 거품 붕괴(기업 중심)", "2008-01-01": "주택담보 부실(금융위기)", "2020-03-01": "코로나(외부 충격, 지원금으로 연체 억제)"}
    rows = []
    for x in C.episodes(D["us_all"], D["spx"], D["us_rec"]):
        top = x["top_known"]
        rows.append([f"<b>{ym(x['start'])}</b><br><span class=meta>{notes.get(x['start'], '')}</span>",
                     f"{x['low'][1]:.2f}%<br><span class=meta>{ym(x['low'][0])} · 침체 {x['low_to_start']}개월 전</span>",
                     f"{x['at_start']:.2f}%",
                     f"{ym(x['spx_top'])}<br><span class=meta>당시 알 수 있던 연체율 {top[1]:.2f}%" + (f" (1년 새 {x['top_yoy']:+.2f}%p)" if x['top_yoy'] is not None else "") + "</span>" if top else ym(x["spx_top"]),
                     f"{x['dd']:.0f}%<br><span class=meta>바닥 {ym(x['spx_bot'])}</span>",
                     f"<b>{x['peak'][1]:.2f}%</b><br><span class=meta>{ym(x['peak'][0])} · 침체 시작 {x['lag_peak']}개월 뒤</span>",
                     (f"주가 바닥이 {x['bot_vs_peak']}개월 먼저" if x["bot_vs_peak"] > 0 else f"연체 정점이 {-x['bot_vs_peak']}개월 먼저")])
    return table(["침체 시작(NBER)", "그 전 연체율 저점", "침체 시작 때", "S&P500 고점", "고점→바닥 낙폭", "연체율 정점", "연체 정점 vs 주가 바닥"], rows)


def condition_table(D, sid):
    s = D[sid]; med = C.quantile(s, .5); rows = []
    for label, cond in C.conditions(s, med):
        o = C.outcomes(s, D["spx"], D["us_rec"], cond)
        if not o: continue
        runs = "-" if label.startswith("전체") else f"{o['runs']}번"
        rows.append([label, f"{o['n']}개 분기<br><span class=meta>묶음 {runs}</span>", f"{o['avg']:+.1f}%", f"{o['med']:+.1f}%", f"{o['down']:.0f}%", f"{o['rec']:.0f}%"])
    return table(["발표를 알게 된 때의 상태", "표본", "이후 12개월 S&P500 평균", "중앙값", "하락한 비율", "12개월 안에 침체"], rows)


def signals(D):
    """대응 단계의 신호를 지금 값으로 판정: [(신호, 켜짐?, 지금 값)]."""
    last = lambda s: D[s][max(D[s])]
    chg = lambda s, n=12: diff(D[s], max(D[s]), n)
    out = [("미국 은행 전체 연체율이 1년 새 0.25%p 이상 상승", chg("us_all") >= .25, f"{chg('us_all'):+.2f}%p"),
           ("미국 신용카드 연체율이 1년 새 0.25%p 이상 상승", chg("us_card") >= .25, f"{chg('us_card'):+.2f}%p"),
           ("한국 은행 기업대출 연체율이 전년 같은 달보다 0.2%p 이상 상승", chg("kr_biz") >= .2 - 1e-9, f"{chg('kr_biz'):+.1f}%p"),
           ("한국 은행 가계대출 연체율이 전년 같은 달보다 0.2%p 이상 상승", chg("kr_house") >= .2 - 1e-9, f"{chg('kr_house'):+.1f}%p"),
           ("미국 은행 대출태도 강화 순비율 20% 이상", last("us_sloos") >= 20, f"{last('us_sloos'):.1f}%"),
           ("미국 장단기 금리차(10년−3개월)가 최근 18개월 안에 역전", any(v < 0 for k, v in D["us_curve"].items() if k >= C.add(max(D["us_curve"]), -18)), f"지금 {last('us_curve'):+.2f}%p"),
           ("미국 실업률이 최근 12개월 최저보다 0.5%p 이상 상승", last("us_unrate") - min(v for k, v in D["us_unrate"].items() if k >= C.add(max(D["us_unrate"]), -12)) >= .5 - 1e-9, f"지금 {last('us_unrate'):.1f}%"),
           ("미국 Baa 회사채 금리차가 1년 새 0.5%p 이상 확대", chg("us_baa") >= .5, f"{chg('us_baa'):+.2f}%p")]
    return out


def companions(D):
    def now(sid, unit, d=2):
        s = D[sid]; k = max(s); y = diff(s, k)
        return f"{fmt(s[k], d)}{unit} <span class=meta>({ym(k)}" + (f", 1년 새 {y:+.{d}f}" if y is not None else "") + ")</span>"
    rows = [[n, why, now(sid, unit, d)] for n, why, sid, unit, d in T.COMPANIONS]
    return table(["지표", "왜 같이 봐야 하나", "지금"], rows)


RATE_ROWS = [("us_card_apr", "미국 신용카드(이자 내는 계좌)", "분기"), ("us_pl_rate", "미국 개인대출 24개월", "분기"), ("us_auto_rate", "미국 신차대출 48개월", "분기"),
             ("us_mort_rate", "미국 30년 주택담보", "월"), ("us_prime", "미국 우대금리", "월"), ("kr_r_house", "한국 은행 가계대출", "월"), ("kr_r_credit", "한국 은행 일반신용대출", "월"),
             ("kr_r_mort", "한국 은행 주택담보", "월"), ("kr_r_corp", "한국 은행 기업대출", "월"), ("kr_r_sme", "한국 은행 중소기업대출", "월"), ("kr_r_sb", "한국 저축은행 일반대출", "월"), ("kr_r_sbh", "한국 저축은행 가계자금", "월")]


def rate_table(D):
    rows = []
    for sid, name, _ in RATE_ROWS:
        s = D.get(sid)
        if not s: continue
        k = max(s); y = diff(s, k)
        rows.append([name, f"<b>{s[k]:.2f}%</b> <span class=meta>{ym(k)}</span>", "-" if y is None else f"{'▲' if y > .005 else '▼' if y < -.005 else '▬'} {y:+.2f}%p",
                     f"{C.percentile(s, s[k]):.0f}%", f"{C.quantile(s, .5):.1f}%", f"{min(s.values()):.1f} ~ {max(s.values()):.1f}%", f"{ym(min(s))}부터"])
    return table(["대출금리", "지금", "1년 새", "과거 중 위치", "중앙값", "최저~최고", "자료"], rows)


def lag_table(D):
    pairs = [("한국 가계대출 금리 → 가계 연체율", D.get("kr_r_house"), D.get("kr_house")), ("한국 중소기업대출 금리 → 기업 연체율", D.get("kr_r_sme"), D.get("kr_biz")),
             ("미국 우대금리 → 은행 전체 연체율", C.quarterly(D.get("us_prime", {})), D["us_all"]), ("미국 카드 금리 → 카드 연체율", C.quarterly(D.get("us_card_apr", {})), D["us_card"])]
    lags = (0, 6, 9, 12, 15, 18, 24)
    rows = []
    for name, a, b in pairs:
        if not a or not b: continue
        got = C.lag_corr(a, b, lags)
        if not got: continue
        best = max(got, key=lambda k: got[k][0])
        rows.append([name] + [(f"<b>{got[l][0]:+.2f}</b>" if l == best else f"{got[l][0]:+.2f}") if l in got else "-" for l in lags] + [f"{min(n for _, n in got.values())}~{max(n for _, n in got.values())}" if len({n for _, n in got.values()}) > 1 else f"{next(iter(got.values()))[1]}"])
    return table(["금리 → 연체율"] + [f"{l}개월 뒤" for l in lags] + ["표본"], rows) + "<p class=meta>1년 변화끼리의 상관(-1~+1). 미국은 분기 값으로 맞춰 계산합니다. 굵은 값은 그 줄에서 가장 큰 상관입니다. 표본 구간이 서로 겹칩니다.</p>"


def rates_section(D):
    house = D.get("kr_r_house")
    ex = T.penalty_example(house[max(house)], ym(max(house))) if house else ""
    return T.PENALTY + ex + "<h3>연체를 키우는 대출금리는 지금 어디에</h3>" + rate_table(D) + "<h3>금리가 오르면 연체율은 얼마 뒤에 따라왔나</h3>" + lag_table(D) + T.RATE_NOTE


def build_case(con, case):
    import report as R
    D = C.load_all(con)
    if not all(D.get(s) for s in ("us_all", "us_card", "kr_biz", "spx", "us_rec", "nyflow_cc", "us_card_small", "kr_aa")):
        R.write_article(f"linkage_{case['id']}", case["title"], f"<h1>🔗 {e(case['title'])}</h1><p>장기 시계열이 아직 없습니다. <code>uv run delinq_fetch.py</code> 를 실행하세요.</p>", "🔗", con, llm=case["llm"], code=CODE)
        return [({"icon": "⚪", "title": "자료 없음"}, "⚪", ["장기 시계열이 아직 없습니다"])]
    sig = signals(D); on = sum(x[1] for x in sig)
    level = "🔴 경계" if on >= 5 else "🟡 주의" if on >= 3 else "🟢 보통"
    last = lambda s: D[s][max(D[s])]
    stage = table(["신호", "지금", "켜짐"], [[s, v, "⚠️ 예" if hit else "아니오"] for s, hit, v in sig])
    plan = table(["단계", "조건(위 신호 수)", "대비(제 의견)"], [list(r) for r in T.PLAN])
    names = ("지금 어디", "원인", "벌어지는 현상", "이자율·주가 비교", "경제 영향", "위험한 수준", "수준 vs 속도", "주가에 앞서는 것", "과거 사례", "양극화·전문가", "위험한 산업", "같이 볼 지표", "대책", "한계·출처")
    toc = "".join(f"<a href='#s{i}'>{i}. {t}</a>" for i, t in enumerate(names, 1))
    h2 = lambda i, t: f"<h2 id=s{i}>{i}. {t}</h2>"
    body = (f"<div class=dq><h1>🔗 {e(case['title'])}</h1><p class=meta><a href='linkage.html'>‹ 지표 연결(복합지수) 목록</a> · <a href='indicators.html'>📊 지표 대시보드</a> · <a href='index.html'>🏠 홈</a> · 조사 {e(case['date'])} · 숫자·그래프는 매일 다시 계산</p>"
            f"<section class='card key'><h3>이 사례가 묻는 것</h3><p>{e(case['question'])}</p><h3>결론부터</h3>{T.CONCLUSION}</section><p class=toc>{toc}</p>"
            "<p class=meta>그래프의 범례(또는 선)를 누르면 그 선이 굵어지고 나머지는 흐려집니다. 다시 누르면 풀립니다. 회색 띠는 미국 경기침체(NBER)입니다.</p>"
            + h2(1, "지금 어디에 있나 — 은행 통계") + now_table(D) +
            "<p class=meta><sup>*</sup> 그 계열의 전체 기간 값 가운데 지금 값 이하인 비율. 🟢 하위 75% · 🟡 상위 25% · 🔴 상위 10%. 공식 위험선이 아니라 이 페이지가 정한 비교 기준입니다. "
            "한국 값은 한국은행 ECOS 901Y054(1일 이상 원금 연체, 소수 첫째 자리)라 금융감독원 발표(1개월 이상 원리금 연체)와 숫자가 조금 다릅니다.</p>" + X.now_graphs(D)
            + h2(2, "왜 늘었나 — 원인") + T.CAUSES
            + h2(3, "지금 벌어지는 현상") + T.PHENOMENA + X.phenomena_graphs(D)
            + h2(4, "연체 이자율 — 연체하면 얼마를 물고, 대출금리는 어디에") + rates_section(D) + X.rate_graphs(D) + X.stock_compare(D)
            + h2(5, "연체율이 많이 오르면 경제에 무슨 일이 생기나") + "<p>연체는 아래 고리를 따라 커집니다. 숫자는 2007~2012년 미국의 실제 값입니다.</p>" + effects(D) + X.effect_graphs(D)
            + h2(6, "위험한 연체율은 얼마인가") + T.THRESHOLD + "<p class=meta>각 계열의 중앙값·평균·최고값 선은 1장의 그래프에 있습니다.</p>"
            + h2(7, "수준이 중요한가, 오르내리는 속도가 중요한가") + T.LEVEL_INTRO + "<h3>미국 은행 전체 연체율 (1986년 이후)</h3>" + condition_table(D, "us_all")
            + "<h3>미국 신용카드 연체율 (1991년 이후)</h3>" + condition_table(D, "us_card") + T.LEVEL_READ + X.lag_answer(D)
            + h2(8, "연체와 관련해 주가보다 앞서는 것은 무엇인가") + X.leading(D)
            + h2(9, "과거에는 얼마였고, 그 뒤 경기와 주가는") + "<h3>미국 — 네 번의 침체 (은행 전체 연체율)</h3>" + episode_table(D) + T.HISTORY_US + "<h3>한국</h3>" + T.HISTORY_KR + X.history_graphs(D)
            + h2(10, "요즘 같은 양극화 시대에는 — 전문가 의견과 근거") + T.EXPERTS
            + h2(11, "저소득층 연체가 늘 때 — 위험한 산업, 경기와 주식 시장") + T.INDUSTRY + T.industry_macro() + X.sector_block(D)
            + h2(12, "꼭 같이 봐야 할 지표") + companions(D) + X.companion_graphs(D)
            + h2(13, f"대책 — 지금 신호는 {on}/{len(sig)}개, {level}") + stage + X.combo_status(D) + "<h3>단계별 대비</h3>" + plan + T.PLAN_NOTE
            + h2(14, "이 분석의 한계와 출처") + f"<section class='card warn'>{T.LIMITS}</section><h3>출처</h3>{T.sources_html()}</div>")
    R.write_article(f"linkage_{case['id']}", case["title"], CSS + body, "🔗", con, llm=case["llm"], code=CODE)
    k = lambda s: f"{last(s):.2f}%"
    return [({"icon": "1️⃣", "title": "미국 은행 연체"}, "🟢" if C.percentile(D["us_all"], last("us_all")) < 75 else "🟡", [f"전체 {k('us_all')} · 카드 {k('us_card')} (분기)"]),
            ({"icon": "2️⃣", "title": "한국 은행 연체"}, "🟢" if C.percentile(D["kr_biz"], last("kr_biz")) < 75 else "🟡", [f"기업 {last('kr_biz'):.1f}% · 가계 {last('kr_house'):.1f}% (월)"]),
            ({"icon": "3️⃣", "title": "대응 신호"}, level.split()[0], [f"신호 {on}/{len(sig)}개 켜짐"])]
