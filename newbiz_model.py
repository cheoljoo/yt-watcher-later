"""태양광 발전 사업 수익 모델 (세전, 연 단위). newbiz_solar.py 의 표·그래프와 페이지의 계산기(JS)가 같은 식을 쓴다.
단위: 금액 만원, 가격 원/kWh."""

BASE = dict(kw=100, unit=130, grid=1100, hours=3.6, degr=0.5, price=147, om=350, om_up=2.0, rent=0, loan=80, rate=1.75, grace=5, repay=10, years=20)


def simulate(**kw):
    p = {**BASE, **kw}
    invest = p["kw"] * p["unit"] + p["grid"]
    loan = invest * p["loan"] / 100
    equity = invest - loan
    bal, principal = loan, loan / p["repay"] if p["repay"] else 0
    rows = []
    for y in range(1, p["years"] + 1):
        gen = p["kw"] * p["hours"] * 365 * (1 - p["degr"] / 100) ** (y - 1)          # kWh
        rev = gen * p["price"] / 10000
        cost = p["om"] * (1 + p["om_up"] / 100) ** (y - 1) + p["rent"]
        interest = bal * p["rate"] / 100
        pay = min(principal, bal) if y > p["grace"] else 0
        if y == p["grace"] + p["repay"]: pay = bal
        bal -= pay
        rows.append(dict(y=y, gen=gen, rev=rev, op=rev - cost, debt=interest + pay, cf=rev - cost - interest - pay, interest=interest))
    return dict(invest=invest, loan=loan, equity=equity, rows=rows, **metrics(invest, equity, rows))


def irr(flows, lo=-0.99):
    hi = 1.0
    npv = lambda r: sum(f / (1 + r) ** i for i, f in enumerate(flows))
    if npv(lo) * npv(hi) > 0: return None
    for _ in range(100):
        mid = (lo + hi) / 2
        if npv(lo) * npv(mid) <= 0: hi = mid
        else: lo = mid
    return mid * 100


def payback(start, flows):
    """누적 현금흐름이 0 이상이 되는 시점(년, 보간). 기간 안에 못 하면 None."""
    acc = -start
    for i, f in enumerate(flows, 1):
        if acc + f >= 0 and f > 0: return i - 1 + (-acc) / f
        acc += f
    return None


def metrics(invest, equity, rows):
    op, cf = [r["op"] for r in rows], [r["cf"] for r in rows]
    debt = [r for r in rows if r["debt"] > 0]
    return dict(rev1=rows[0]["rev"], op1=rows[0]["op"], yield1=rows[0]["op"] / invest * 100,
                payback=payback(invest, op), eq_payback=payback(equity, cf),
                profit=sum(op) - invest - sum(r["interest"] for r in rows),
                roi=(sum(op) - invest - sum(r["interest"] for r in rows)) / invest * 100,
                irr=irr([-invest] + op), eq_irr=irr([-equity] + cf) if equity > 0 else None,
                min_cf=min(cf), dscr=min((r["op"] / r["debt"] for r in debt), default=None))


SCENARIOS = [("우대 포함 163원", dict(price=163)), ("기준 147원", dict(price=147)), ("하락 130원", dict(price=130)), ("비관 110원", dict(price=110))]


# ── 땅을 살 때 / 빌릴 때: 같은 돈을 예금(세전 4%)에 넣은 것과의 교차점 (세후) ──
# pyeong 면적(평), land 평당 땅값(만원), lease 평당 연 임대료(만원), buy_cost 취득세·등기·중개(%), prep 농지전용 부담금·토목(만원, 빌려도 사업자 부담으로 가정),
# hold 땅 보유세(만원/년), growth 땅값 연 변동(%), sell_cost 팔 때 중개 등(%), gain_tax 양도차익 세율(%), demolish 20년 뒤 철거·원상복구(만원, 설비 고철값을 뺀 순액),
# tax 발전소득에 붙는 세율(%, 지방소득세 포함), deposit 예금 금리(%, 세전), dep_tax 이자소득세(%)
LAND = dict(pyeong=600, land=8.0, lease=0.6, buy_cost=4.6 + 0.9, prep=500, hold=10, growth=0.0, sell_cost=0.9, gain_tax=30.0, demolish=1000, tax=16.5, deposit=4.0, dep_tax=15.4)


def deposit_rate(p=None):
    p = p or LAND
    return p["deposit"] * (1 - p["dep_tax"] / 100) / 100


def compare(buy, loan=0, price=BASE["price"], **kw):
    """buy=True 땅 매입, False 임차. loan=설비 대출 비율(%). 땅값은 항상 자기 돈. 해마다 남은 돈은 예금과 같은 세후 금리로 굴린다.
    반환의 diff[t] = (t년 말에 손에 쥘 수 있는 돈) - (같은 돈을 예금했을 때). 설비는 중간에 못 판다고 보아 0, 땅은 그해에 판다고 본다."""
    p = {**LAND, **kw}
    r = deposit_rate(p)
    sim = simulate(price=price, loan=loan, rent=0 if buy else p["pyeong"] * p["lease"])
    land = p["pyeong"] * p["land"] if buy else 0
    start = sim["equity"] + p["prep"] + land * (1 + p["buy_cost"] / 100)
    dep = (sim["invest"] + p["prep"]) / BASE["years"]                  # 설비 감가상각(20년 정액, 경비 처리)
    cash, bal, diff, flows = 0.0, sim["loan"], [-(start - land * (1 - p["sell_cost"] / 100))], [-start]
    for x in sim["rows"]:
        hold = p["hold"] if buy else 0
        taxable = x["op"] - hold - dep - x["interest"]
        flow = x["op"] - hold - x["debt"] - max(0.0, taxable) * p["tax"] / 100      # 적자는 이월 없이 세금 0 으로 단순화
        bal -= x["debt"] - x["interest"]
        if x["y"] == BASE["years"]: flow -= p["demolish"]
        value = land * (1 + p["growth"] / 100) ** x["y"]
        sale = value * (1 - p["sell_cost"] / 100) - max(0.0, value - land * (1 + p["buy_cost"] / 100)) * p["gain_tax"] / 100
        cash = cash * (1 + r) + flow
        diff.append(cash + sale - bal - start * (1 + r) ** x["y"])
        flows.append(flow)
    flows[-1] += sale - bal
    return dict(start=start, land=land, flows=flows, diff=diff, cross=crossing(diff), irr=irr(flows, -0.5), rent=0 if buy else p["pyeong"] * p["lease"],
                year1=flows[1], final=start * (1 + r) ** BASE["years"] + diff[-1], deposit_final=start * (1 + r) ** BASE["years"])


def crossing(diff):
    """이 시점부터 끝(20년)까지 계속 예금보다 앞서게 되는 때(년, 보간). 끝에 뒤지면 None."""
    if diff[-1] < 0: return None
    i = len(diff) - 1
    while i > 0 and diff[i - 1] >= 0: i -= 1
    return 0.0 if i == 0 else i - 1 + (-diff[i - 1]) / (diff[i] - diff[i - 1])
