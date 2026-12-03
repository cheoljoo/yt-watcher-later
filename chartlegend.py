"""선 그래프의 범례: 범례(또는 선)를 누르면 그 선이 굵어지고 앞으로 나오며 나머지는 흐려진다. 다시 누르면 풀린다(여러 개 고르기 가능).

쓰는 법: 범례와 SVG 를 wrap() 으로 감싸고, SVG 안의 계열마다 group(키, 내용) 으로 묶으며 선에는 class=ln 을 준다.
report.page() 가 본문에 data-lgw 가 있으면 ASSETS 를 붙인다. 그래프를 JS 로 다시 그리는 페이지는 그린 뒤 window.lgApply(감싼 요소) 를 부른다."""
from html import escape as e


def button(key, color, label, cls=""):
    """범례 단추 하나. label 은 이미 안전한 HTML 이어야 한다."""
    return f"<button type=button data-s='{e(str(key))}' aria-pressed=false{' ' + cls if cls else ''}><i style='background:{color}'></i><span>{label}</span></button>"


def legend(items):
    """[(키, 색, 이름)] → 범례."""
    return "<div class=lgb>" + "".join(button(k, c, e(n)) for k, c, n in items) + "</div>"


def group(key, content):
    return f"<g data-s='{e(str(key))}'>{content}</g>"


def wrap(inner):
    return f"<div data-lgw>{inner}</div>"


ASSETS = """<style>
.lgb{display:flex;flex-wrap:wrap;gap:4px 6px;font-size:12.5px;margin:4px 0}
.lgb button{font:inherit;color:var(--mu);background:none;border:1px solid transparent;border-radius:999px;padding:2px 9px;cursor:pointer;text-align:left}
.lgb button:hover{border-color:var(--bd)}.lgb button[aria-pressed=true]{border-color:var(--fg);color:var(--fg);font-weight:700}
.lgb i{display:inline-block;width:14px;height:3px;vertical-align:middle;margin-right:5px}.lgb button[aria-pressed=true] i{height:6px}
svg g[data-s].on .ln{stroke-width:4.5}svg g[data-s].off{opacity:.2}
</style>
<script>(function(){
var chosen=new WeakMap();
function set(w){var s=chosen.get(w);if(!s){s=new Set();chosen.set(w,s)}return s}
function apply(w){var s=set(w),some=s.size>0;
 [].forEach.call(w.querySelectorAll('.lgb button[data-s]'),function(b){b.setAttribute('aria-pressed',s.has(b.dataset.s)?'true':'false')});
 [].forEach.call(w.querySelectorAll('svg g[data-s]'),function(g){var on=s.has(g.dataset.s);g.classList.toggle('on',some&&on);g.classList.toggle('off',some&&!on);
  if(some&&on){var top=g.parentNode.querySelector(':scope > .cur');g.parentNode.insertBefore(g,top)}})}          // 고른 선을 앞으로(안내선·마우스 판 아래)
function toggle(w,k){var s=set(w);if(s.has(k))s.delete(k);else s.add(k);apply(w)}
window.lgApply=apply;
document.addEventListener('click',function(ev){var t=ev.target;if(!t.closest)return;var w=t.closest('[data-lgw]');if(!w)return;
 var b=t.closest('.lgb button[data-s]');if(b){toggle(w,b.dataset.s);return}
 var svg=t.closest('svg');if(!svg)return;var found=null,near=9;      // 선을 눌러도 된다: 누른 곳에서 가장 가까운 선(9px 안)
 [].forEach.call(svg.querySelectorAll('g[data-s]'),function(g){[].forEach.call(g.querySelectorAll('.ln'),function(p){var m=p.getScreenCTM(),len=p.getTotalLength();if(!m)return;
  for(var a=0;a<=len;a+=3){var q=p.getPointAtLength(a),d=Math.hypot(q.x*m.a+m.e-ev.clientX,q.y*m.d+m.f-ev.clientY);if(d<near){near=d;found=g.dataset.s}}})});
 if(found!==null&&w.querySelector('.lgb button[data-s="'+found+'"]'))toggle(w,found)});
})();</script>"""
