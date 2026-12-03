"""'연체율 상승 시 대책' 사례의 계산. DB(delinq_series)만 읽는다.

미국 분기 연체율은 분기가 끝나고 약 두 달 뒤에 발표되므로, 날짜가 'YYYY-분기첫달' 인 값은 그로부터 5개월 뒤에야 알 수 있다고 보고 계산한다(PUB_LAG).
과거 값은 지금 시점의 개정치라 당시에 본 값과 다를 수 있다."""
import statistics
import delinq_fetch as F

PUB_LAG = 5          # 분기 첫 달 → 발표를 알 수 있는 달


def add(m, k):
    t = int(m[:4]) * 12 + int(m[5:7]) - 1 + k
    return f"{t // 12}-{t % 12 + 1:02d}-01"


def months(a, b):
    return (int(b[:4]) - int(a[:4])) * 12 + int(b[5:7]) - int(a[5:7])


def rec_starts(rec):
    ks = sorted(rec)
    return [k for i, k in enumerate(ks) if i and rec[k] and not rec[ks[i - 1]]]


def known(series, month):
    """month 시점에 발표돼 있던 마지막 분기 값 (날짜, 값)."""
    ks = [k for k in series if add(k, PUB_LAG) <= month]
    return (max(ks), series[max(ks)]) if ks else None


def yoy(series, k):
    p = add(k, -12)
    return series[k] - series[p] if p in series else None


def episodes(s, spx, rec):
    """미국 경기침체마다: 침체 전 연체율 저점과 상승, 침체 시작 때 값, 이후 정점, 그리고 S&P500 고점·저점."""
    out = []
    for st in rec_starts(rec):
        before = {k: v for k, v in s.items() if add(st, -48) <= k < st}
        after = {k: v for k, v in s.items() if st <= k <= add(st, 27)}
        if len(before) < 4 or not after: continue
        low = min(before, key=before.get)
        peak = max(after, key=after.get)
        sp = {k: v for k, v in spx.items() if add(st, -18) <= k <= st}                 # 침체 시작 전 18개월 안의 고점
        top = max(sp, key=sp.get)
        bt = {k: v for k, v in spx.items() if top <= k <= add(st, 30)}
        bot = min(bt, key=bt.get)
        k_top, k_bot = known(s, top), known(s, bot)
        out.append(dict(start=st, low=(low, before[low]), at_start=before[max(before)], peak=(peak, after[peak]), lag_peak=months(st, peak),
                        low_to_start=months(low, st), spx_top=top, spx_bot=bot, dd=(spx[bot] / spx[top] - 1) * 100,
                        top_known=k_top, top_yoy=yoy(s, k_top[0]) if k_top else None, bot_known=k_bot, top_vs_start=months(top, st), bot_vs_peak=months(bot, peak)))
    return out


def outcomes(s, spx, rec, cond, first="1986-01-01"):
    """조건에 맞는 분기마다, 발표를 알게 된 달부터 12개월의 S&P500 수익률과 그 12개월 안에 침체가 있었는지."""
    got, runs, prev = [], 0, False
    for k in sorted(s):
        a = add(k, PUB_LAG)
        if k < first or a not in spx or add(a, 12) not in spx: continue
        hit = cond(k, s[k], yoy(s, k))
        if hit:
            ret = (spx[add(a, 12)] / spx[a] - 1) * 100
            soon = any(rec.get(add(a, i), 0) for i in range(1, 13))
            got.append((k, ret, soon))
            runs += not prev
        prev = hit
    if not got: return None
    r = [x[1] for x in got]
    return dict(n=len(got), runs=runs, avg=statistics.mean(r), med=statistics.median(r), down=sum(x < 0 for x in r) / len(r) * 100,
                rec=sum(x[2] for x in got) / len(got) * 100)


def conditions(s, med):
    """수준과 방향을 나눠 비교하는 조건들."""
    up = lambda y: y is not None and y > 0
    return [("전체 분기(비교 기준)", lambda k, v, y: y is not None),
            (f"수준 높음(중앙값 {med:.1f}% 이상) · 1년 새 상승", lambda k, v, y: v >= med and up(y)),
            (f"수준 높음({med:.1f}% 이상) · 1년 새 하락·보합", lambda k, v, y: y is not None and v >= med and not up(y)),
            (f"수준 낮음({med:.1f}% 미만) · 1년 새 상승", lambda k, v, y: v < med and up(y)),
            (f"수준 낮음({med:.1f}% 미만) · 1년 새 하락·보합", lambda k, v, y: y is not None and v < med and not up(y)),
            ("1년 새 +0.25%p 이상 상승(수준 무관)", lambda k, v, y: y is not None and y >= .25),
            ("1년 새 +1.0%p 이상 급등(수준 무관)", lambda k, v, y: y is not None and y >= 1.0)]


def percentile(series, v):
    xs = list(series.values())
    return sum(x <= v for x in xs) / len(xs) * 100


def quantile(series, q):
    xs = sorted(series.values())
    return xs[min(len(xs) - 1, int(q * len(xs)))]


def quarterly(s):
    """월 표기가 어긋난 분기 값(2·5·8·11월 등)을 분기 첫 달로 맞춘다."""
    return {f"{k[:4]}-{(int(k[5:7]) - 1) // 3 * 3 + 1:02d}-01": v for k, v in sorted(s.items())}


def lag_corr(rate, dq, lags):
    """금리의 1년 변화와, lag 개월 뒤 연체율의 1년 변화의 상관. {lag: (상관, 표본 수)}."""
    x = {k: rate[k] - rate[add(k, -12)] for k in rate if add(k, -12) in rate}
    y = {k: dq[k] - dq[add(k, -12)] for k in dq if add(k, -12) in dq}
    out = {}
    for lag in lags:
        pairs = [(x[k], y[add(k, lag)]) for k in x if add(k, lag) in y]
        if len(pairs) < 24: continue
        a, b = zip(*pairs)
        if len(set(a)) < 2 or len(set(b)) < 2: continue
        out[lag] = (statistics.correlation(a, b), len(pairs))
    return out


def load_all(con):
    import delinq_data as S
    return {x[0]: F.load(con, x[0]) for x in S.SERIES}


# ── 주가보다 앞서는가 ────────────────────────────────────────────
def change(s, n):
    return {k: s[k] - s[add(k, -n)] for k in s if add(k, -n) in s}


def pct_change(s, n):
    return {k: (s[k] / s[add(k, -n)] - 1) * 100 for k in s if add(k, -n) in s and s[add(k, -n)]}


def fill_monthly(s):
    """분기 값을 다음 값이 나오기 전까지 이어 월 값으로."""
    if not s: return {}
    out, k, last, end = {}, min(s), None, add(max(s), 2)
    while k <= end:
        last = s.get(k, last); out[k] = last; k = add(k, 1)
    return out


def available(s, lag):
    """발표를 알 수 있는 달 기준으로 옮긴다."""
    return {add(k, lag): v for k, v in s.items()}


def corr(x, y, first="1900-01-01", last="2100-01-01"):
    ks = [k for k in x if k in y and first <= k <= last]
    if len(ks) < 36: return None
    a, b = [x[k] for k in ks], [y[k] for k in ks]
    if len(set(a)) < 2 or len(set(b)) < 2: return None
    return statistics.correlation(a, b)


def forward(stock, n=12):
    """{달: 그 달부터 n개월 뒤까지의 주가 수익률 %}"""
    return {k: (stock[add(k, n)] / stock[k] - 1) * 100 for k in stock if add(k, n) in stock}


def lead_test(signal, stock, split):
    """발표 시점 기준 신호와 이후 12개월 수익률의 상관: (전체, 앞 구간, 뒤 구간, 표본 달 수). 음수 = 신호가 높을수록 이후 주가가 약했음."""
    f = forward(stock)
    ks = [k for k in signal if k in f]
    return corr(signal, f), corr(signal, f, last=add(split, -1)), corr(signal, f, first=split), len(ks)


def on_off(signal, stock, hit):
    """신호가 켜진 달과 아닌 달의 이후 12개월: (켜진 달 수, 켜졌을 때 평균, 하락 비율, 꺼졌을 때 평균, 하락 비율)."""
    f = forward(stock)
    a = [f[k] for k, v in signal.items() if k in f and hit(v)]
    b = [f[k] for k, v in signal.items() if k in f and not hit(v)]
    if len(a) < 6 or len(b) < 6: return None
    down = lambda xs: sum(x < 0 for x in xs) / len(xs) * 100
    return len(a), statistics.mean(a), down(a), statistics.mean(b), down(b)


def cross(item_change, stock_ret, lags=range(-18, 19, 3)):
    """항목의 1년 변화와 주가의 1년 수익률의 시차 상관. lag>0 = 항목이 먼저(주가가 lag 개월 뒤), lag<0 = 주가가 먼저. {lag: 상관}."""
    out = {}
    for lag in lags:
        c = corr(item_change, {add(k, -lag): v for k, v in stock_ret.items()})
        if c is not None: out[lag] = c
    return out


def strongest(c):
    """절댓값이 가장 큰 시차."""
    return max(c, key=lambda k: abs(c[k])) if c else None
