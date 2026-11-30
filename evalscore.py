"""평가 지수: '나중에 확인할 것'의 판정 결과를 점수로. 시청 성향·모든 채널·확인한 것·영상 카드가 함께 쓴다(DB 만 읽는다).
적중 점수(0~100) = (적중×100 + 부분×50) ÷ (적중+부분+빗나감)."""
from collections import defaultdict

MIN_JUDGED = 5                       # 채널·인물 등 묶음에 점수를 매기는 최소 판정 수(그보다 적으면 '표본 부족')
LIGHTS = (("confirmed", "🟢 적중"), ("partial", "🟡 부분"), ("refuted", "🔴 빗나감"))
HEAD = "<th>🎯 적중 점수<th>판정/전체" + "".join(f"<th>{t}" for _, t in LIGHTS)
LEGEND = ("<p class=meta><b>평가 지수</b> · 영상에서 뽑은 '나중에 확인할 것'(예측)을 AI가 확인일 뒤에 판정한 결과입니다. "
          "<b>적중 점수</b>(0~100) = (🟢 적중×100 + 🟡 부분×50) ÷ (🟢+🟡+🔴). 채널·인물·카테고리 등은 판정이 " + str(MIN_JUDGED) + "건 미만이면 '표본 부족'. "
          "<b>판정/전체</b> = 지금까지 판정한 수 / 전체 예측 수(괄호는 진행률). 🟢·🟡·🔴 의 %는 셋을 합한 것에 대한 비율입니다. "
          "⚪ 판단 불가는 판정 수에는 넣고 점수·비율에서는 뺍니다.</p>")


def by_video(con):
    """{video_id: {status: 개수}}"""
    out = defaultdict(dict)
    for r in con.execute("SELECT video_id,status,count(*) k FROM checks GROUP BY 1,2"): out[r["video_id"]][r["status"]] = r["k"]
    return out


def tally(checks, ids):
    t = defaultdict(int)
    for vid in ids:
        for st, k in checks.get(vid, {}).items(): t[st] += k
    return t


def score(t, min_judged=MIN_JUDGED):
    """(점수(정수) 또는 None, 판정 수, 전체 수)"""
    n = t.get("confirmed", 0) + t.get("partial", 0) + t.get("refuted", 0)
    total = sum(t.values()); judged = total - t.get("pending", 0)
    sc = int((t.get("confirmed", 0) * 100 + t.get("partial", 0) * 50) / n + 0.5) if n and n >= min_judged else None
    return sc, judged, total


def share(t, key):
    n = sum(t.get(k, 0) for k, _ in LIGHTS)
    return f"{t.get(key, 0)} <span class=meta>({t.get(key, 0) * 100 / n:.0f}%)</span>" if n else "<span class=meta>-</span>"


def cells(t):
    """HEAD 와 짝이 되는 5칸."""
    sc, judged, total = score(t)
    if not total: return "<td class=meta>-<td class=meta>예측 없음" + "<td class=meta>-" * len(LIGHTS)
    first = f"<b style='font-size:16px'>{sc}</b>" if sc is not None else f"<span class=meta>{'표본 부족' if judged else '판정 전'}</span>"
    return (f"<td>{first}<td style='white-space:nowrap'>{judged}/{total} <span class=meta>({judged * 100 / total:.0f}%)</span>"
            + "".join(f"<td style='white-space:nowrap'>{share(t, k)}" for k, _ in LIGHTS))


def summary(t, title="🎯 모두 평가 지수", legend=True):
    unk = f"<p class=meta>⚪ 판단 불가 {t['unknown']}건</p>" if t.get("unknown") else ""
    return f"<section class=card><h3>{title}</h3><div style='overflow-x:auto'><table><tr>{HEAD}</tr><tr>{cells(t)}</tr></table></div>{unk}{LEGEND if legend else ''}</section>"


def line(t):
    """영상 한 개의 확인 결과 한 줄(영상 카드 제목 옆). 영상은 예측이 몇 개뿐이라 판정이 1건이어도 점수를 적는다."""
    sc, judged, total = score(t, 1)
    if not total: return ""
    parts = [f"{ic.split()[0]} {t.get(k, 0)}" + (f" ({t.get(k, 0) * 100 / (judged - t.get('unknown', 0)):.0f}%)" if t.get(k) else "") for k, ic in LIGHTS] if judged - t.get("unknown", 0) else []
    if t.get("unknown"): parts.append(f"⚪ {t['unknown']}")
    parts.append(f"⏳ 대기 {t.get('pending', 0)}")
    if sc is not None: parts.append(f"🎯 {sc}점")
    return " · ".join(parts)


def range_inputs(cls):
    """적중 점수 범위 입력 칸(이상·이하). 비워 두면 거르지 않는다."""
    box = lambda k, label: (f"<label>{label} <input type=number class='{cls}' data-k='{k}' min=0 max=100 step=5 placeholder='모두' "
                            f"style='font:inherit;width:5.5em;padding:3px 8px;border:1px solid var(--bd);border-radius:8px;background:var(--card);color:var(--fg)'></label>")
    return box("min", "🎯 적중 점수 이상") + box("max", "이하")
