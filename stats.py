"""시청 성향 분석 페이지 (reports/stats.html): 어떤 채널을 많이 보는가, 어떤 인물이 나오는 영상을 많이 보는가.
DB 만 읽는다(LLM·네트워크 없음). report.build_all 이 마지막에 호출하므로 매일 cron 끝에 갱신된다."""
from collections import defaultdict
from html import escape as e
import auth as AUTH
import report as R
import evalscore as S

TOP = 30
SHOW = 3                             # 이름을 펼쳤을 때 보여 주는 최근 영상 수(늘리려면 이 숫자만 바꾼다)

def bar(n, mx): return f"<span style='display:inline-block;height:.7em;width:{max(2, int(120 * n / mx)) if mx else 2}px;background:#4c8bf5;border-radius:3px;vertical-align:middle'></span>"
def hm(sec): return f"{sec // 3600}시간 {sec % 3600 // 60}분" if sec >= 3600 else f"{sec // 60}분"
def _nosc(vid):
    from report import nosc
    return nosc(vid)

def link(v): return _nosc(v['id']) + f"<a href='{e(v['page'])}.html#v-{e(v['id'])}'>{e((v['title'] or '')[:50])}</a>"

def mini(checks, v):
    """영상 목록 한 줄 뒤에 붙는 확인 결과."""
    t = S.line(S.tally(checks, [v["id"]]))
    return f" <span class=meta>· {t}</span>" if t else ""

# 표의 줄(tr[data-r])을 주 카테고리·적중 점수로 거르고 정렬한다. 거르는 범위는 .scope 안, TOP 표는 data-top 줄까지만 보인다.
JS = """<script>(function(){
var cat=document.getElementById('st-cat'),who=document.getElementById('st-who'),so=document.getElementById('st-sort'),nums=[].slice.call(document.querySelectorAll('input.st-num')),info=document.getElementById('st-info');
function val(k){var x=nums.filter(function(i){return i.dataset.k===k})[0];return x&&x.value!==''?+x.value:null}
function apply(){var c=cat?cat.value:'all',w=who?who.value:'all',lo=val('min'),hi=val('max'),m=so?so.value:null,shownAll=0,matchAll=0;
 [].slice.call(document.querySelectorAll('table[data-tb]')).forEach(function(tb){
  var rows=[].slice.call(tb.querySelectorAll('tr[data-r]')),top=+tb.dataset.top||0,n=0,hit=0;
  if(m){var key=function(r){return m==='sc'?(r.dataset.sc===''?-1:+r.dataset.sc):+r.getAttribute('data-'+m)};
   rows.sort(function(a,b){return (m==='i'?0:key(b)-key(a)||(+b.dataset.n)-(+a.dataset.n))||(+a.dataset.i)-(+b.dataset.i)});rows.forEach(function(r){r.parentNode.appendChild(r)})}
  rows.forEach(function(r){var ok=(c==='all'||!r.hasAttribute('data-cat')||r.dataset.cat===c)&&(w==='all'||(r.dataset.w||'').split('|').indexOf(w)>=0);
   if(lo!==null||hi!==null){var s=r.dataset.sc;ok=ok&&s!==''&&(lo===null||+s>=lo)&&(hi===null||+s<=hi)}
   if(ok){hit++}var on=ok&&(!top||n<top);r.hidden=!on;if(on){n++;var no=r.querySelector('.rn');if(no)no.textContent=n}});
  shownAll+=n;matchAll+=hit});
 if(info)info.textContent='조건에 맞는 항목 '+matchAll+'개'}
if(cat)cat.onchange=apply;if(who)who.onchange=apply;if(so)so.onchange=apply;nums.forEach(function(i){i.oninput=apply});apply()})();
</script>"""
WIDE = "<style>main{max-width:1150px}.tw{overflow-x:auto}tr[data-r][hidden]{display:none}</style>"

def filter_bar(cats, sort=False, keep=False, whos=()):
    first = "<option value=i>기본 순서</option>" if keep else ""        # 월별 표처럼 원래 순서가 있는 페이지
    o = "<option value=all>모두</option>" + "".join(f"<option value='{e(c)}'>{R.CAT_ICON.get(c, '📌')} {e(c)}</option>" for c in cats)
    wo = "<option value=all>모두</option>" + "".join(f"<option value='{e(v)}'>{e(lbl)}</option>" for v, lbl in whos)
    sel = "font:inherit;padding:4px 8px"
    h = f"<label>🗂️ 주 카테고리 <select id=st-cat style='{sel}'>{o}</select></label> <label>👤 Who <select id=st-who style='{sel}'>{wo}</select></label> {S.range_inputs('st-num')}"
    if sort: h += f" <label>↕️ 정렬(큰 것 먼저) <select id=st-sort style='{sel}'>{first}<option value=n>영상 수</option><option value=sc>적중 점수</option><option value=g>🟢 적중 수</option></select></label>"
    return (f"<div style='display:flex;flex-wrap:wrap;gap:10px 16px;margin:14px 0;align-items:center'>{h}</div>"
            f"<p class=meta>점수 칸을 채우면 점수가 있는 줄(판정 {S.MIN_JUDGED}건 이상)만 남습니다. <span id=st-info></span></p>")

def row_attr(t, i, n, cat=None, whos=()):
    sc = S.score(t)[0]
    return (f" data-r data-i={i} data-n={n} data-g={t.get('confirmed', 0)} data-sc='{'' if sc is None else sc}' data-w='{e('|'.join(sorted(whos)))}'"
            + (f" data-cat='{e(cat)}'" if cat is not None else ""))

def build(con):
    vs = [dict(r, page=r["run_id"] or r["processed_date"]) for r in con.execute(
        "SELECT id,title,channel,owner,category,subtag,duration_sec,view_count,upload_date,watched_at,run_id,processed_date FROM videos WHERE status='done'")]
    n = len(vs)
    if not n: return
    total = sum(v["duration_sec"] or 0 for v in vs); watched = sum(1 for v in vs if v["watched_at"])
    body = (f"<h1>📈 내 시청 성향</h1><p class=meta>저장해 둔 영상 {n}개 기준 (분석 완료분) · 총 길이 {hm(total)} · 본 날짜 기록 {watched}개 · "
            f"<a href='index.html'>🏠 홈</a></p>")

    checks = S.by_video(con)
    vwho = AUTH.who_of_videos(con)
    w_of = lambda lst: {w for x in lst for w in vwho.get(x["id"], ())}
    who_opts = AUTH.who_options(con, [w for ws in vwho.values() for w in ws])
    tal = lambda lst: S.tally(checks, [x["id"] for x in lst])
    body += S.summary(tal(vs))

    def items(lst):
        recent = sorted(lst, key=lambda x: (x["upload_date"] or "", x["id"]), reverse=True)
        more = f"<li class=meta>… 외 {len(lst) - SHOW}개 (최근 {SHOW}개만 표시)</li>" if len(lst) > SHOW else ""
        return "".join("<li>" + link(x) + mini(checks, x) + "</li>" for x in recent[:SHOW]) + more

    def main_cat(lst):
        c = defaultdict(int)
        for x in lst: c[x["category"] or "기타"] += 1
        return max(c, key=c.get)

    byid = {v["id"]: v for v in vs}
    plist = [(r["video_id"], r["name"].strip(), (r["role"] or "").strip()) for r in con.execute("SELECT video_id,name,role FROM people")
             if r["video_id"] in byid and r["name"]]

    def chan_rows(sub):
        ch = defaultdict(list)
        for v in sub: ch[v["channel"] or "(알 수 없음)"].append(v)
        return sorted(ch.items(), key=lambda kv: (-len(kv[1]), -sum(x["duration_sec"] or 0 for x in kv[1])))

    def chan_table(rows, limit):
        mx = len(rows[0][1]); t = f"<tr><th>#<th>채널<th>영상 수{S.HEAD}<th>총 길이<th>주 카테고리<th>저장한 사람</tr>"
        for i, (name, lst) in enumerate(rows, 1):
            cat, tl = main_cat(lst), tal(lst)
            owners = ", ".join(sorted({x["owner"] or "-" for x in lst}))
            t += (f"<tr{row_attr(tl, i, len(lst), cat, w_of(lst))}{' hidden' if limit and i > limit else ''}><td class=rn>{i}<td><details><summary><b>{e(name)}</b></summary><ul>{items(lst)}</ul></details>"
                  f"<td>{bar(len(lst), mx)} {len(lst)}{S.cells(tl)}<td>{hm(sum(x['duration_sec'] or 0 for x in lst))}<td>{R.CAT_ICON.get(cat, '📌')} {e(cat)}<td>👤 {e(owners)}</tr>")
        return f"<div class=tw><table data-tb data-top={limit or 0}>{t}</table></div>"

    def people_rows(sub):
        ids = {v["id"] for v in sub}; pp = defaultdict(lambda: {"vids": {}, "roles": defaultdict(int)})
        for vid, name, role in plist:
            if vid in ids: d = pp[name]; d["vids"][vid] = byid[vid]; d["roles"][role] += 1
        return sorted(pp.items(), key=lambda kv: (-len(kv[1]["vids"]), kv[0]))

    def people_table(prow, limit):
        mx = len(prow[0][1]["vids"]); t = f"<tr><th>#<th>인물<th>나온 영상 수{S.HEAD}<th>주 카테고리<th>대표 직함·소속<th>주로 나온 채널</tr>"
        for i, (name, d) in enumerate(prow, 1):
            lst = list(d["vids"].values()); role = max(d["roles"], key=d["roles"].get)
            chs = defaultdict(int)
            for x in lst: chs[x["channel"] or "-"] += 1
            top_ch = ", ".join(f"{c}({k})" for c, k in sorted(chs.items(), key=lambda kv: -kv[1])[:2])
            cat, tl = main_cat(lst), tal(lst)
            t += (f"<tr{row_attr(tl, i, len(lst), cat, w_of(lst))}{' hidden' if limit and i > limit else ''}><td class=rn>{i}<td><details><summary><b>{e(name)}</b></summary><ul>{items(lst)}</ul></details>"
                  f"<td>{bar(len(lst), mx)} {len(lst)}{S.cells(tl)}<td>{R.CAT_ICON.get(cat, '📌')} {e(cat)}<td class=meta>{e(role[:60])}<td class=meta>{e(top_ch)}</tr>")
        return f"<div class=tw><table data-tb data-top={limit or 0}>{t}</table></div>"

    rows = chan_rows(vs)
    allcats = sorted({v["category"] or "기타" for v in vs}, key=lambda c: R.CAT_ORDER.index(c) if c in R.CAT_ORDER else len(R.CAT_ORDER))
    page_all = (f"<h1>📺 모든 채널 ({len(rows)}개)</h1><p class=meta>채널 이름을 누르면 최근 영상 {SHOW}개 · <a href='stats.html'>‹ 시청 성향</a> · <a href='index.html'>🏠 홈</a></p>"
                f"{S.summary(tal(vs))}{filter_bar(allcats, sort=True, whos=who_opts)}{chan_table(rows, 0)}")
    (R.OUT / "stats_channels.html").write_text(R.page("모든 채널", WIDE + page_all + JS, "📺"), encoding="utf-8")

    # 주제(browse.html 과 같은 분류: 카테고리 / 카테고리·소주제)별로 채널·인물 TOP 을 미리 만들어 두고 선택에 따라 보여 준다
    cats, subs = {}, {}
    for v in vs:
        c, sb = v["category"] or "기타", v["subtag"] or "기타"
        cats[c] = cats.get(c, 0) + 1; subs.setdefault(c, {})[sb] = subs.setdefault(c, {}).get(sb, 0) + 1
    order = sorted(cats, key=lambda c: R.CAT_ORDER.index(c) if c in R.CAT_ORDER else len(R.CAT_ORDER))
    topics = [("all", "모두", len(vs), vs)]
    for c in order:
        topics.append((f"c:{c}", f"{R.CAT_ICON.get(c, '📌')} {c}", cats[c], [v for v in vs if (v["category"] or "기타") == c]))
        for sb, k in sorted(subs[c].items(), key=lambda kv: (-kv[1], kv[0])):
            topics.append((f"s:{c}/{sb}", f"\u00a0\u00a0└ {sb}", k, [v for v in vs if (v["category"] or "기타") == c and (v["subtag"] or "기타") == sb]))
    opts, blocks = "", ""
    for i, (key, label, k, sub) in enumerate(topics):
        opts += f"<option value='{i}'>{e(label)} ({k})</option>"
        cr, pr = chan_rows(sub), people_rows(sub); one = sum(1 for _, l in cr if len(l) == 1)
        ph = (f"<h2>🧑 자주 나오는 인물 TOP {min(TOP, len(pr))} <span class=meta>(전체 {len(pr)}명 — 진행자·출연자·인용 인물 모두 포함)</span></h2><p class=meta>인물의 점수는 그 인물이 <b>나온 영상의 예측</b> 합계입니다. 본인이 한 예측만 가려낸 것은 아닙니다.</p>{people_table(pr, TOP)}"
              if pr else "<h2>🧑 자주 나오는 인물</h2><p class=meta>이 주제의 영상에서 뽑힌 인물이 없습니다.</p>")
        blocks += (f"<div class=tp id=tp-{i}{'' if i == 0 else ' hidden'}><h2>📺 많이 보는 채널 TOP {min(TOP, len(cr))} <span class=meta>(전체 {len(cr)}개 채널, 1개짜리 {one}개 · 영상 {k}개)</span></h2>"
                   f"{S.summary(tal(sub), f'🎯 {e(label.strip().lstrip(chr(9492) + chr(32)))} 평가 지수', legend=False) if i else ''}"
                   f"{'<p><a href=stats_channels.html>📺 모든 채널 ' + str(len(cr)) + '개 보기 ›</a></p>' if i == 0 else ''}{chan_table(cr, TOP)}{ph}</div>")
    body += ("<div style='margin:14px 0'><label>🏷️ 주제 <select id=tp-sel style='font:inherit;padding:4px 8px'>" + opts + "</select></label> <span class=meta>고른 주제의 영상만으로 채널·인물 TOP 을 다시 셉니다 (browse.html 의 주제와 같은 분류)</span></div>"
             + filter_bar(order, sort=True, keep=True, whos=who_opts) + blocks + "<script>(function(){var s=document.getElementById('tp-sel');s.onchange=function(){document.querySelectorAll('.tp').forEach(function(d){d.hidden=d.id!=='tp-'+s.value})}})()</script>")

    # 카테고리·저장한 사람·월별
    def group_table(title, head, key, order=None, fmt=lambda k: e(str(k)), limit=None, cat=None):
        g = defaultdict(list)
        for v in vs: g[key(v)].append(v)
        keys = sorted(g, key=order(g) if order else (lambda k: (-len(g[k]), str(k))), reverse=False)[:limit]
        mx = max(len(x) for x in g.values())
        r = "".join(f"<tr{row_attr(tal(g[k]), i, len(g[k]), cat(k) if cat else None, w_of(g[k]))}><td><details><summary>{fmt(k)}</summary><ul>{items(g[k])}</ul></details><td>{bar(len(g[k]), mx)} {len(g[k])}{S.cells(tal(g[k]))}</tr>" for i, k in enumerate(keys))
        return f"<h2>{title}</h2><div class=tw><table data-tb><tr><th>{head}<th>영상 수{S.HEAD}</tr>{r}</table></div>"
    catf = lambda k: f"{R.CAT_ICON.get(k, '📌')} {e(k)}"
    body += group_table("🗂️ 카테고리별", "카테고리", lambda v: v["category"] or "기타", fmt=catf, cat=lambda k: k)
    body += group_table("🏷️ 세부 카테고리별", "카테고리 / 세부", lambda v: (v["category"] or "기타", v["subtag"] or "기타"),
                        fmt=lambda k: f"{catf(k[0])} / <b>{e(k[1])}</b>", cat=lambda k: k[0])
    body += group_table("👤 저장한 사람별", "저장한 사람", lambda v: v["owner"] or "-")
    mon = defaultdict(list)
    for v in vs: mon[(v["upload_date"] or "알 수 없음")[:7]].append(v)
    mx = max(len(x) for x in mon.values())
    body += (f"<h2>🗓️ 영상 업로드 월별</h2><div class=tw><table data-tb><tr><th>월<th>영상 수{S.HEAD}</tr>"
             + "".join(f"<tr{row_attr(tal(mon[k]), i, len(mon[k]))}><td><details><summary>{e(k)}</summary><ul>{items(mon[k])}</ul></details><td>{bar(len(mon[k]), mx)} {len(mon[k])}{S.cells(tal(mon[k]))}</tr>" for i, k in enumerate(sorted(mon, reverse=True)[:18])) + "</table></div>")
    body += "<p class=meta>‘많이 본다’는 재생목록에 저장해 둔 영상 수 기준입니다(시청 기록은 일부만 있음). 인물은 LLM이 영상에서 뽑은 이름이라 표기가 다르면 다른 사람으로 셉니다.</p>"
    (R.OUT / "stats.html").write_text(R.page("시청 성향", WIDE + body + JS, "📈"), encoding="utf-8")
