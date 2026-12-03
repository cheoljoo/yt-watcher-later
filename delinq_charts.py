"""'연체율' 사례의 그래프. 한 그림 안의 칸(panel)마다 y축 하나이며, 단위가 다른 값은 칸을 나누거나 표준화(zchart)해서 겹친다.
범례를 누르면 그 선이 굵어진다(chartlegend)."""
import math, statistics
from html import escape as e
import chartlegend as CL
import delinq_calc as C

CSS = """<style>:root{--s1:#257de0;--s2:#f47230;--s3:#00b894;--s4:#f2a600;--s5:#e87ba4;--s6:#008300;--s7:#4a3aa7;--s8:#e34948;--shade:rgba(120,120,120,.17)}
@media(prefers-color-scheme:dark){:root{--s1:#338ced;--s2:#e76624;--s3:#00a888;--s4:#d28e05;--s5:#d55181;--s6:#008300;--s7:#9085e9;--s8:#e66767;--shade:rgba(200,200,200,.13)}}
.dq figure{margin:14px 0;background:var(--card);border:1px solid var(--bd);border-radius:10px;padding:12px}.dq figcaption{font-weight:700;font-size:14px}
.dq figure svg{width:100%;min-width:640px;height:auto;display:block}.dq figure svg text{fill:var(--mu);font-size:11.5px}
.dq .grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(330px,1fr));gap:10px}.dq .grid figure{margin:0}.dq .grid figure svg{min-width:0}</style>"""


def fmt(v, d=2):
    return "-" if v is None else f"{v:,.0f}" if abs(v) >= 1000 else f"{v:.{d}f}"


def _shade(rec, first, last, px, y0, y1):
    g, run = "", None
    for k in sorted(x for x in (rec or {}) if first <= x <= last):
        if rec[k] and run is None: run = k
        if not rec[k] and run is not None:
            g += f"<rect x={px(run):.1f} y={y0} width={max(2, px(k) - px(run)):.1f} height={y1 - y0} fill='var(--shade)'><title>미국 경기침체 {run[:7]} ~ {C.add(k, -1)[:7]}</title></rect>"; run = None
    return g


def _years(first, last, px, y):
    span = C.months(first, last); step = 5 if span > 240 else 2 if span > 96 else 1; g = ""
    for year in range(int(first[:4]) + 1, int(last[:4]) + 1):
        if year % step == 0: g += f"<text x={px(f'{year}-01-01'):.1f} y={y} text-anchor=middle>{year}</text>"
    return g


def panels(title, parts, rec=None, since="1985-01-01", note="", width=820, digits=1):
    """parts=[{label, series:[(이름, {월: 값})], log, h, zero, hlines:[(값, 글자, 글자 위치 0~1)]}] — 칸마다 따로 y축, x축은 함께."""
    got = []
    for p in parts:
        ss = [(n, {k: v for k, v in s.items() if k >= since}) for n, s in p["series"]]
        got.append((p, [(n, s) for n, s in ss if len(s) > 1]))
    every = [s for _, ss in got for _, s in ss]
    if not every or not all(ss for _, ss in got): return ""
    first, last = min(min(s) for s in every), max(max(s) for s in every)
    span = max(C.months(first, last), 1)
    W, X0, X1 = width, 50, width - 46
    px = lambda k: X0 + (X1 - X0) * C.months(first, k) / span
    g, top, n, keys = "", 6, 0, []
    for p, ss in got:
        h = p.get("h", 216); y0, y1 = top + (16 if p.get("label") else 8), top + h
        log = p.get("log"); tr = math.log10 if log else (lambda v: v)
        hl = p.get("hlines", ())
        vals = [tr(v) for _, s in ss for v in s.values()] + [tr(x[0]) for x in hl] + ([0] if p.get("zero") else [])
        lo, hi = min(vals), max(vals); pad = (hi - lo) * .06 or 1; low = lo - pad; hi += pad
        lo = max(low, 0) if not p.get("zero") and not log and lo >= 0 else low
        py = lambda v, lo=lo, hi=hi, y0=y0, y1=y1, tr=tr: y1 - (y1 - y0) * (tr(v) - lo) / (hi - lo)
        if p.get("label"): g += f"<text x={X0} y={top + 10} style='font-weight:700;fill:var(--fg)'>{e(p['label'])}</text>"
        g += _shade(rec, first, last, px, y0, y1)
        ticks = 4 if h > 140 else 2
        for i in range(ticks + 1):
            t = lo + (hi - lo) * i / ticks; v = 10 ** t if log else t; y = y1 - (y1 - y0) * i / ticks
            g += f"<line x1={X0} x2={X1} y1={y:.1f} y2={y:.1f} stroke='var(--bd)'/><text x={X0 - 6} y={y + 4:.1f} text-anchor=end>{fmt(v, 0 if abs(v) >= 100 else digits)}</text>"
        if p.get("zero"): g += f"<line x1={X0} x2={X1} y1={py(0):.1f} y2={py(0):.1f} stroke='var(--fg)' opacity=.55 />"
        for v, label, at in hl:
            g += f"<line x1={X0} x2={X1} y1={py(v):.1f} y2={py(v):.1f} stroke='var(--mu)' stroke-dasharray='5 4'/><text x={X0 + 4 + (X1 - X0 - 90) * at:.1f} y={py(v) - 3:.1f} style='fill:var(--fg)'>{e(label)}</text>"
        ends = []
        for name, s in ss:
            n += 1; col = f"var(--s{(n - 1) % 8 + 1})"; ks = sorted(s)
            body = f"<polyline class=ln fill=none stroke='{col}' stroke-width=2 stroke-linejoin=round points='" + " ".join(f"{px(k):.1f},{py(s[k]):.1f}" for k in ks) + "'/>"
            for k in ks[::max(1, len(ks) // 80)]: body += f"<circle cx={px(k):.1f} cy={py(s[k]):.1f} r=5 fill=transparent><title>{e(name)} {k[:7]}: {fmt(s[k])}</title></circle>"
            k = ks[-1]; body += f"<circle cx={px(k):.1f} cy={py(s[k]):.1f} r=3.5 fill='{col}'/>"
            ends.append([py(s[k]), n, body, px(k), s[k], col]); keys.append((n, col, name))
        ends.sort(); prev = -99
        for y, key, body, x, v, col in ends:                       # 끝 값 글자가 겹치지 않게 아래로 밀기
            ty = max(y + 4, prev + 12); prev = ty
            g += CL.group(key, body + f"<text x={x + 6:.1f} y={ty:.1f} style='fill:{col};font-weight:700'>{fmt(v, 0 if abs(v) >= 100 else digits)}</text>")
        top = y1 + 8
    H = top + 16
    g += _years(first, last, px, H - 4)
    return (f"<figure data-lgw><figcaption>{e(title)}</figcaption>{CL.legend(keys)}<div class=wide><svg viewBox='0 0 {W} {H}' role=img aria-label='{e(title)}'>{g}</svg></div>"
            + (f"<div class=meta>{note}</div>" if note else "") + "</figure>")


def chart(title, series, rec=None, since="1985-01-01", zero=False, hlines=(), log=False, note="", digits=1, h=216, width=820):
    """칸 하나. hlines=[(값, 글자)]"""
    return panels(title, [dict(series=series, zero=zero, log=log, h=h, hlines=[(v, t, 0) for v, t in hlines])], rec, since, note, width, digits)


def stats_chart(title, name, s, rec=None, since="1985-01-01"):
    """한 계열에 중앙값·평균·최고값 선(그 계열의 전체 기간)."""
    s = {k: v for k, v in s.items() if k >= since}
    if len(s) < 2: return ""
    med, avg, (mx, mk) = statistics.median(s.values()), statistics.mean(s.values()), max((v, k) for k, v in s.items())
    k = max(s)
    return panels(title, [dict(series=[(name, s)], h=190, hlines=[(med, f"중앙값 {med:.2f}", 0), (avg, f"평균 {avg:.2f}", .45), (mx, f"최고 {mx:.2f} ({mk[:7]})", .62)])],
                  rec, since, f"지금 {s[k]:.2f}% ({k[:7]}) · {min(s)[:7]}부터", width=430, digits=1)


def zchart(title, series, rec=None, since="2005-01-01", note=""):
    """단위가 다른 지표를 한 칸에: 보이는 기간의 평균을 0, 표준편차를 1 로 맞춘 값. 마우스를 올리면 원래 값."""
    ss = []
    for name, s, unit in series:
        s = {k: v for k, v in s.items() if k >= since}
        if len(s) < 8: continue
        m, d = statistics.mean(s.values()), statistics.pstdev(s.values()) or 1
        ss.append((name, s, {k: (v - m) / d for k, v in s.items()}, unit))
    if not ss: return ""
    first, last = min(min(x[1]) for x in ss), max(max(x[1]) for x in ss); span = max(C.months(first, last), 1)
    W, H, X0, X1, Y0, Y1 = 820, 330, 40, 808, 12, 304
    lo = min(min(x[2].values()) for x in ss) - .2; hi = max(max(x[2].values()) for x in ss) + .2
    px = lambda k: X0 + (X1 - X0) * C.months(first, k) / span
    py = lambda v: Y1 - (Y1 - Y0) * (v - lo) / (hi - lo)
    g = _shade(rec, first, last, px, Y0, Y1)
    for v in range(math.ceil(lo), math.floor(hi) + 1):
        g += f"<line x1={X0} x2={X1} y1={py(v):.1f} y2={py(v):.1f} stroke='var(--bd)' stroke-width={1 if v else 2} /><text x={X0 - 6} y={py(v) + 4:.1f} text-anchor=end>{v:+d}</text>"
    keys = []
    for n, (name, raw, z, unit) in enumerate(ss, 1):
        col = f"var(--s{(n - 1) % 8 + 1})"; ks = sorted(z)
        body = f"<polyline class=ln fill=none stroke='{col}' stroke-width=1.8 stroke-linejoin=round points='" + " ".join(f"{px(k):.1f},{py(z[k]):.1f}" for k in ks) + "'/>"
        for k in ks[::max(1, len(ks) // 70)]: body += f"<circle cx={px(k):.1f} cy={py(z[k]):.1f} r=5 fill=transparent><title>{e(name)} {k[:7]}: {fmt(raw[k])}{e(unit)} (표준화 {z[k]:+.1f})</title></circle>"
        k = ks[-1]; body += f"<circle cx={px(k):.1f} cy={py(z[k]):.1f} r=3.5 fill='{col}'/>"
        g += CL.group(n, body); keys.append((n, col, f"{name} (지금 {fmt(raw[k])}{unit})"))
    g += _years(first, last, px, H - 8)
    return (f"<figure data-lgw><figcaption>{e(title)}</figcaption>{CL.legend(keys)}<div class=wide><svg viewBox='0 0 {W} {H}' role=img aria-label='{e(title)}'>{g}</svg></div>"
            f"<div class=meta>y축은 각 지표를 보이는 기간의 평균 0 · 표준편차 1 로 맞춘 값입니다(+1 = 평소보다 꽤 높음). 선이 많으니 범례를 눌러 비교할 것만 굵게 하세요. {note}</div></figure>")


def rebased(s, start, end):
    """start 를 100 으로."""
    if start not in s: return {}
    return {k: v / s[start] * 100 for k, v in s.items() if start <= k <= end}


def grid(items):
    return "<div class=grid>" + "".join(items) + "</div>"
