"""목록 페이지의 선택 칸(주제·기간 등)·정렬·페이지 나누기. '날짜·주제별 보기'와 같은 모양이며 브라우저에서 걸러낸다.
항목에는 item() 의 속성을 붙이고, 위에 bar(), 아래에 tail() 을 둔다. 한 페이지에 목록 하나."""
from html import escape as e

RECENT = ((7, "최근 1주일"), (30, "최근 1개월"), (90, "최근 3개월"), (180, "최근 6개월"), (365, "최근 1년"))
AHEAD = ((7, "1주일 안"), (30, "1개월 안"), (90, "3개월 안"), (180, "6개월 안"), (365, "1년 안"))   # 앞으로의 날짜(지난 것 포함)


def item(date, gid=None, **fields):
    """항목 속성. date='YYYY-MM-DD', fields 의 값은 문자열이나 목록(하나라도 맞으면 보임). 같은 gid 는 함께 보이고 함께 숨는다."""
    out = f" data-lf data-d='{e((date or '')[:10])}'" + (f" data-g='{e(str(gid))}'" if gid else "")
    for k, v in fields.items():
        vals = v if isinstance(v, (list, tuple)) else [v]
        out += f" data-f-{k}='{e('|'.join(str(x) for x in vals))}'"
    return out


def counted(values):
    """[(값, 라벨)] — 값 목록에서 중복 없이, 많은 것부터."""
    n = {}
    for v in values: n[v] = n.get(v, 0) + 1
    return [(v, v) for v in sorted(n, key=lambda k: (-n[k], k))]


def topics(rows, order=(), icons=None):
    """(category, subtag) 목록 -> 주제 선택지(대분류와 └ 소분류). 항목에는 topic_values() 를 붙인다."""
    cats = {}
    for c, s in rows:
        cats.setdefault(c or "기타", {}).setdefault(s or "기타", 0)
        cats[c or "기타"][s or "기타"] += 1
    out = []
    for c in sorted(cats, key=lambda c: (list(order).index(c) if c in order else len(order), c)):
        out.append((f"c:{c}", f"{(icons or {}).get(c, '📌')} {c}"))
        out += [(f"s:{c}/{s}", f"  └ {s}") for s in sorted(cats[c], key=lambda s: (-cats[c][s], s))]
    return out


def topic_values(cat, sub):
    return [f"c:{cat or '기타'}", f"s:{cat or '기타'}/{sub or '기타'}"]


def bar(selects, date_label="기간", ahead=False, sort=(("desc", "최근 것 먼저"), ("asc", "오래된 것 먼저")), per=(20, 50, 100)):
    """selects=[(키, 라벨, [(값, 글자)])]. per=None 이면 페이지를 나누지 않는다."""
    def sel(attr, label, opts, first=True):
        o = "<option value=all>모두</option>" if first else ""
        o += "".join(f"<option value='{e(str(v))}' data-l='{e(t)}'>{e(t)}</option>" for v, t in opts)
        return f"<label>{label} <select {attr}>{o}</select></label>"
    h = "".join(sel(f"data-k='{k}'", label, opts) for k, label, opts in selects)
    h += sel("data-k='_r'" + (" data-ahead=1" if ahead else ""), f"📅 {date_label}", AHEAD if ahead else RECENT)
    if sort: h += sel("data-sort", "↕️ 정렬", sort, False)
    if per: h += sel("data-per", "📄 한 페이지", [(n, f"{n}개") for n in per], False)
    return CSS + f"<div class='bar lf-bar'>{h}</div><p class=meta id=lf-info></p>"


def tail():
    return "<div class=pager id=lf-pager></div>" + JS


CSS = """<style>
.bar{position:sticky;top:0;z-index:5;background:var(--bg);border-bottom:1px solid var(--bd);padding:10px 0;display:flex;flex-wrap:wrap;gap:10px 16px;align-items:center}
.bar label{font-size:13px;color:var(--mu)}.bar select{font:inherit;margin-left:4px;padding:4px 8px;border:1px solid var(--bd);border-radius:8px;background:var(--card);color:var(--fg);max-width:100%}
.pager{display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin:12px 0}.pager button{font:inherit;padding:3px 11px;border:1px solid var(--bd);border-radius:8px;background:var(--card);color:var(--fg);cursor:pointer}
.pager button.on{background:var(--ac);color:#fff;border-color:var(--ac)}.pager button:disabled{opacity:.4;cursor:default}
[data-lf][hidden]{display:none!important}
</style>"""

JS = """<script>(function(){
var els=[].slice.call(document.querySelectorAll('[data-lf]')),sels=[].slice.call(document.querySelectorAll('.lf-bar select[data-k]')),
 so=document.querySelector('.lf-bar select[data-sort]'),pp=document.querySelector('.lf-bar select[data-per]'),info=document.getElementById('lf-info'),pager=document.getElementById('lf-pager'),page=1;
var groups=[],by={};els.forEach(function(x,i){var k=x.dataset.g||('#'+i);if(!by[k]){by[k]={d:x.dataset.d,i:i,els:[]};groups.push(by[k])}by[k].els.push(x)});
function ymd(d){return d.getFullYear()+'-'+('0'+(d.getMonth()+1)).slice(-2)+'-'+('0'+d.getDate()).slice(-2)}
function shift(n){var d=new Date();d.setDate(d.getDate()+n);return ymd(d)}
function match(g,s){var v=s.value;if(v==='all')return true;var x=g.els[0];
 if(s.dataset.k==='_r')return s.dataset.ahead?g.d<=shift(+v):g.d>=shift(-v);
 return (x.getAttribute('data-f-'+s.dataset.k)||'').split('|').indexOf(v)>=0}
function recount(){sels.forEach(function(s){[].forEach.call(s.options,function(o){if(o.value==='all')return;var keep=s.value;s.value=o.value;var n=groups.filter(function(g){return match(g,s)}).length;s.value=keep;o.textContent=o.dataset.l+' ('+n+')'})})}
recount();
document.addEventListener('ck-stars',function(ev){recount();if(ev.detail.refilter)apply()});      // 확인 항목 별표(checkstar)가 바뀌면
function apply(){var view=groups.filter(function(g){return sels.every(function(s){return match(g,s)})});
 if(so){var sg=so.value==='asc'?1:-1;groups.slice().sort(function(a,b){return a.d<b.d?-sg:a.d>b.d?sg:a.i-b.i}).forEach(function(g){g.els.forEach(function(x){x.parentNode.appendChild(x)})});
  view.sort(function(a,b){return a.d<b.d?-sg:a.d>b.d?sg:a.i-b.i})}
 var per=pp?+pp.value:view.length||1,pages=Math.max(1,Math.ceil(view.length/per));if(page>pages)page=pages;
 var shown=view.slice((page-1)*per,page*per);
 groups.forEach(function(g){var on=shown.indexOf(g)>=0;g.els.forEach(function(x){x.hidden=!on})});
 info.textContent='조건에 맞는 항목 '+view.length+'개 / 전체 '+groups.length+'개'+(pages>1?' · '+page+'/'+pages+' 쪽':'');
 if(pager){pager.textContent='';if(pages>1){var btn=function(label,to,off,on){var b=document.createElement('button');b.type='button';b.textContent=label;b.disabled=off;if(on)b.className='on';b.onclick=function(){page=to;apply()};pager.appendChild(b)};
   btn('‹ 이전',page-1,page<=1);for(var i=Math.max(1,page-3);i<=Math.min(pages,page+3);i++)btn(String(i),i,false,i===page);btn('다음 ›',page+1,page>=pages)}}
 document.dispatchEvent(new CustomEvent('lf-applied'))}
[].slice.call(document.querySelectorAll('.lf-bar select')).forEach(function(s){s.onchange=function(){page=1;apply()}});
apply()})();</script>"""
