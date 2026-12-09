"""액션 페이지 (reports/actions.html): 해봐야 할 것을 모아 보고, 해본 메모를 적고, 'Action Done'(처리완료)을 표시한다.
액션은 두 종류 — 🎬 동영상('🎯 직접 해보기', 표 actions) / 💬 나의 의견('의견 action', 표 opinion_actions). 주제·종류·처리 여부·페이지당 개수를 골라 본다.
저장은 opinion_server.py -> 각 표 (경로: 동영상 /action*, 의견 /opinion_action*)."""
from html import escape as e
import auth as AUTH
import db as D
import opinions as O

CSS = """<style>
.ac{border:1px solid var(--bd);border-left:4px solid #e8590c;border-radius:12px;padding:10px 14px;margin:12px 0;background:var(--card)}
.ac.k-opinion{border-left-color:#7048e8}.ac.done{opacity:.7}
.ty{display:inline-block;font-size:12px;border-radius:99px;padding:0 9px;margin-right:6px;color:#fff;background:#e8590c}.k-opinion .ty{background:#7048e8}
.ac textarea{width:100%;min-height:90px;box-sizing:border-box;font:inherit;padding:8px;border:1px solid var(--bd);border-radius:8px;background:transparent;color:inherit}
.ac button{font:inherit;margin:6px 6px 0 0;padding:6px 14px;border-radius:8px;border:1px solid var(--bd);background:transparent;color:inherit;cursor:pointer}
.ac button.ac-save{background:var(--ac);border-color:var(--ac);color:#fff}
.ac button.ac-mark.on{background:#e8590c;border-color:#e8590c;color:#fff}.k-opinion button.ac-mark.on{background:#7048e8;border-color:#7048e8}
.ac button.ac-done.on{background:#1a8a4a;border-color:#1a8a4a;color:#fff;font-weight:600}
.ac .op-my{white-space:pre-wrap;background:var(--chip);border-radius:8px;padding:8px 10px;margin:6px 0}.ac .op-ai{white-space:pre-wrap;border-left:4px solid var(--ac);padding:6px 10px;margin:6px 0}.ac .ac-plan{background:var(--chip);border-left:4px solid #e8590c;border-radius:8px;padding:8px 10px;margin:8px 0}
.rpb{display:inline-block;font-size:11.5px;font-weight:700;border-radius:99px;padding:0 9px;margin-right:6px;color:#fff;background:#1971c2}.ar-row{margin-top:6px}.ac button.ar-btn{border-color:#1971c2;color:#1971c2}.ac button.ar-btn.on{background:#1971c2;color:#fff}.ac button[hidden]{display:none}
</style>"""

JS = AUTH.JS + """<script>(function(){
var API='api/';
function post(path,body,msg,cb){
 msg.textContent='저장 중…';
 ytwlFetch(API+path,body).then(function(p){
  if(p[0]==401){msg.textContent='❌ 로그인이 필요합니다';return}
  msg.textContent=(p[1].ok?'✅ ':'❌ ')+p[1].message;if(p[1].ok&&cb)cb()}).catch(function(){msg.textContent='❌ 저장 서버에 연결하지 못했습니다'})}
var items=[].slice.call(document.querySelectorAll('.ac')),
 fT=document.getElementById('f-topic'),fK=document.getElementById('f-type'),fD=document.getElementById('f-done'),fW=document.getElementById('f-who'),fP=document.getElementById('f-per'),
 fR=document.getElementById('f-report'),info=document.getElementById('ac-info'),pg=[document.getElementById('pg-top'),document.getElementById('pg-bot')],page=1,view=[];
function apply(){var t=fT.value,k=fK.value,d=fD.value,w=fW?fW.value:'all',rp=fR.value;
 view=items.filter(function(x){if(k!=='all'&&x.dataset.k!==k)return false;if(d!=='all'&&x.dataset.done!==d)return false;
  if(w!=='all'&&x.dataset.w!==w)return false;
  if(rp==='yes'&&x.dataset.rp!=='yes')return false;if(rp==='no'&&x.dataset.rp==='yes')return false;if(rp==='wait'&&x.dataset.rp!=='wait')return false;
  if(t!=='all'){var a=t.slice(0,2),v=t.slice(2);if(a==='c:'&&x.dataset.c!==v)return false;if(a==='s:'&&x.dataset.s!==v)return false}return true});render()}
function render(){var per=+fP.value,n=view.length,pages=Math.max(1,Math.ceil(n/per));if(page>pages)page=pages;
 var a=(page-1)*per,b=Math.min(n,a+per),show=new Set(view.slice(a,b));
 items.forEach(function(x){x.hidden=!show.has(x)});
 view.slice(a,b).forEach(function(x,i){x.querySelector('.no').textContent='#'+(a+i+1)+' '});
 info.textContent=n?('조건에 맞는 액션 '+n+'개 중 '+(a+1)+'–'+b+'번째 · '+page+'/'+pages+' 쪽'):'조건에 맞는 액션이 없습니다';
 pg.forEach(function(p){p.innerHTML='';if(pages<2)return;function btn(l,pn,dis,on){var q=document.createElement('button');q.textContent=l;q.disabled=dis;if(on)q.className='on';q.onclick=function(){page=pn;render();window.scrollTo(0,0)};p.appendChild(q)}
  btn('‹ 이전',page-1,page<=1);var lo=Math.max(1,page-3),hi=Math.min(pages,page+3);if(lo>1)btn('1',1,false,page===1);if(lo>2)p.appendChild(document.createTextNode('…'));
  for(var i=lo;i<=hi;i++)btn(String(i),i,false,i===page);if(hi<pages-1)p.appendChild(document.createTextNode('…'));if(hi<pages)btn(String(pages),pages,false,page===pages);btn('다음 ›',page+1,page>=pages)})}
function paintMark(x,on){var b=x.querySelector('.ac-mark'),o=x.dataset.k==='opinion';b.classList.toggle('on',on);b.setAttribute('aria-pressed',on?'true':'false');
 b.textContent=(o?'💬 의견 action':'🎯 직접 해볼 것')+(on?' (표시됨)':' (해제됨)');x.style.opacity=on?'':'.4'}
function paintDone(x,done){var b=x.querySelector('.ac-done');b.classList.toggle('on',done);b.setAttribute('aria-pressed',done?'true':'false');b.textContent=done?'✅ Action Done (처리완료)':'Action Done';
 x.classList.toggle('done',done);x.dataset.done=done?'yes':'no'}
items.forEach(function(x){var vid=x.getAttribute('data-vid'),pre=x.dataset.k==='opinion'?'opinion_':'',ta=x.querySelector('textarea'),m=x.querySelector('.ac-msg');
 ta.dataset.saved=ta.value;
 x.querySelector('.ac-save').onclick=function(){var v=ta.value;post(pre+'action_comment',{id:vid,text:v},m,function(){ta.dataset.saved=v})};
 x.querySelector('.ac-mark').onclick=function(){var on=!this.classList.contains('on');if(!on&&!confirm('액션 표시를 해제할까요? (메모는 보관됩니다)'))return;post(pre+'action',{id:vid,on:on},m,function(){paintMark(x,on)})};
 x.querySelector('.ac-done').onclick=function(){var d=!this.classList.contains('on');post(pre+'action_done',{id:vid,on:d},m,function(){paintDone(x,d)})};
 ta.addEventListener('input',function(){ta.dataset.dirty=1})});
// 보고서 요청 버튼: 같은 영상의 동영상 액션·의견 액션은 상태를 함께 쓴다
function paintR(vid,st,path){items.forEach(function(x){if(x.getAttribute('data-vid')!==vid)return;var b=x.querySelector('.ar-btn');if(!b)return;
 if(st==='done'){b.hidden=true;x.dataset.rp='yes';if(path&&!x.querySelector('.ar-link')){var a=document.createElement('a');a.className='ar-link';a.href=path;a.textContent='📑 보고서 보기 ›';b.parentNode.appendChild(a)}return}
 b.dataset.st=st;x.dataset.rp=st==='wait'?'wait':'no';b.classList.toggle('on',st==='wait');
 b.textContent=st==='wait'?'⏳ 보고서 생성 요청됨 (누르면 취소)':st==='failed'?'⚠️ 생성 실패 — 다시 요청':'📑 별도 페이지 생성(LLM)'})}
items.forEach(function(x){var b=x.querySelector('.ar-btn');if(!b)return;b.onclick=function(){var vid=x.getAttribute('data-vid'),on=b.dataset.st!=='wait';
 if(on){var tas=items.filter(function(y){return y.getAttribute('data-vid')===vid}).map(function(y){return y.querySelector('textarea')}),msg=x.querySelector('.ac-msg');
  if(tas.some(function(t){return t.value!==t.dataset.saved})){msg.textContent='❌ 고친 글을 먼저 저장하세요 (저장 버튼)';return}
  if(!tas.some(function(t){return (t.dataset.saved||'').trim()})){msg.textContent="❌ 먼저 '직접 해보고 느낀 점' 칸에 질문이나 요청을 쓰고 저장을 누르세요";x.querySelector('textarea').focus();return}}
 post('action_report',{id:vid,on:on},x.querySelector('.ac-msg'),function(){paintR(vid,on?'wait':'none')})}});
fetch(API+'action_reports').then(function(r){return r.ok?r.json():null}).then(function(all){if(!all)return;Object.keys(all).forEach(function(v){paintR(v,all[v].state,all[v].path)});apply()}).catch(function(){});
[fT,fK,fD,fW,fR].forEach(function(s){if(s)s.onchange=function(){page=1;apply()}});fP.onchange=function(){page=1;render()};apply();
// 페이지가 낡았을 수 있으니 서버의 최신 상태를 받아 맞춘다
function syncPlan(x,plan){var box=x.querySelector('.ac-plan'),p=(plan||'').trim();
 if(!p){if(box)box.remove();return}
 if(!box){box=document.createElement('div');box.className='ac-plan';var b=document.createElement('b');b.textContent='🎯 무엇을 직접 해볼 것인가';
  var d=document.createElement('div');d.style.whiteSpace='pre-wrap';box.appendChild(b);box.appendChild(d);x.insertBefore(box,x.querySelector('textarea'))}
 box.querySelector('div').textContent=p}
['video','opinion'].forEach(function(k){fetch(API+(k==='opinion'?'opinion_actions':'actions')).then(function(r){return r.ok?r.json():null}).then(function(all){if(!all)return;
 items.forEach(function(x){var d=x.dataset.k===k&&all[x.getAttribute('data-vid')];if(!d)return;paintMark(x,d.on);paintDone(x,d.done);if(k==='video')syncPlan(x,d.plan);var ta=x.querySelector('textarea');if(!ta.dataset.dirty){ta.value=d.comment;ta.dataset.saved=d.comment}});apply()}).catch(function(){})});
})();</script>"""

def rows(con):
    """표시가 켜진 액션 전부(두 종류), 표시한 최신순. 의견 액션은 의견이 남아 있는 것만."""
    out = [dict(r, kind="video") for r in con.execute("""SELECT a.*, u.email AS who, v.title, v.channel, v.category, v.subtag, v.one_liner, COALESCE(v.run_id, v.processed_date) AS page
              FROM actions a LEFT JOIN accounts u ON u.id=a.account_id JOIN videos v ON v.id=a.video_id WHERE a.on_flag=1""")]
    out += [dict(r, kind="video") for r in con.execute("""SELECT a.*, u.email AS who, t.title, 'TODO' AS channel, 'TODO' AS category, t.category AS subtag, t.summary AS one_liner, 'todo' AS page
              FROM actions a LEFT JOIN accounts u ON u.id=a.account_id JOIN todos t ON t.id=a.video_id WHERE a.on_flag=1""")]
    ops = {r["video_id"]: r for r in con.execute(O.OP_ROWS + "WHERE my_opinion IS NOT NULL AND my_opinion<>''")}
    for a in con.execute("SELECT oa.*, u.email AS who FROM opinion_actions oa LEFT JOIN accounts u ON u.id=oa.account_id WHERE oa.on_flag=1"):
        o = ops.get(a["video_id"])
        if o: out.append(dict(a, kind="opinion", title=o["title"], channel=o["channel"], category=o["category"], subtag=o["subtag"], page=o["page"],
                              my_opinion=o["my_opinion"], ai_reply=o["ai_reply"], ai_llm=o["ai_llm"]))
    return sorted(out, key=lambda r: r["on_at"] or "", reverse=True)

def _item(r, rep=None):
    import report as R
    import action_report as AR
    st = AR.state(rep)
    label = {"none": "📑 별도 페이지 생성(LLM)", "wait": "⏳ 보고서 생성 요청됨 (누르면 취소)", "failed": "⚠️ 생성 실패 — 다시 요청", "done": ""}[st]
    rp = (f"<button type=button class='ar-btn{' on' if st == 'wait' else ''}' data-st={st}{' hidden' if st == 'done' else ''}>{label}</button>"
          + (f" <a class=ar-link href='{e(rep['path'])}'><b>📑 보고서 보기: {e(rep['title'] or '')} ›</b></a>" if st == 'done' else ''))
    badge = "<span class=rpb>📑 REPORT</span>" + AR.badge(rep) if st == 'done' else ''
    vid, op, done = r["video_id"], r["kind"] == "opinion", bool(r["done"])
    cat, sub = r["category"] or "기타", r["subtag"] or "기타"
    url, text = O.target(vid, r["page"]); link = f"<a href='{e(url)}'>{text} 가기 ›</a>"
    if op:
        content = (f"<div class=op-my><b>💬 나의 의견</b><br>{e(r['my_opinion'])}</div>"
                   + (f"<div class=op-ai><b>🤖 AI 의견</b> <span class=meta>({e(r['ai_llm'] or '-')})</span><br>{e(r['ai_reply'])}</div>" if r["ai_reply"]
                      else "<div class=meta>🤖 AI 의견은 다음 새벽 실행에서 달립니다.</div>"))
    else:
        content = f"<div style='margin:6px 0'>{e(r['one_liner'] or '')}</div>"
        plan = (r.get("plan") or "").strip()
        if plan: content += f"<div class=ac-plan><b>🎯 무엇을 직접 해볼 것인가</b><div style='white-space:pre-wrap'>{e(plan)}</div></div>"
    who = r.get("who") or ""
    return (f"<div class='ac k-{r['kind']}{' done' if done else ''}' hidden data-vid='{e(vid)}' data-k={r['kind']} data-done={'yes' if done else 'no'} data-w='{e(who)}' data-rp={'yes' if st == 'done' else 'wait' if st == 'wait' else 'no'} data-c='{e(cat)}' data-s='{e(cat + '/' + sub)}'>"
            f"<span class=ty>{'💬 나의 의견' if op else '📝 TODO' if vid.startswith('todo:') else '🎬 동영상'}</span>{badge}{R.nosc(vid)}<b><span class=no></span>{e(r['title'])}</b>"
            f"<div class=meta>📺 {e(r['channel'] or '')} · {e(cat)}/{e(sub)} · {('👤 ' + e(who) + ' · ') if who else ''}표시 {e((r['on_at'] or '').replace('T', ' '))}"
            + (f" · 처리완료 {e((r['done_at'] or '')[:10])}" if done else "") + f" · {link}</div>{content}"
            f"<textarea placeholder='직접 해보고 느낀 점·결과를 적고 저장을 누르세요. 액션 보고서를 만들려면 더 알고 싶은 질문·요청도 여기에 적고 저장한 뒤 생성 버튼을 누르세요'>{e(r['comment'] or '')}</textarea>"
            f"<button type=button class=ac-save>저장</button>"
            f"<button type=button class='ac-mark on' aria-pressed=true>{'💬 의견 action' if op else '🎯 직접 해볼 것'} (표시됨)</button>"
            f"<button type=button class='ac-done{' on' if done else ''}' aria-pressed={'true' if done else 'false'}>{'✅ Action Done (처리완료)' if done else 'Action Done'}</button>"
            f"<div class=ar-row>{rp}</div>"
            f" <span class='ac-msg meta'></span></div>")

def _options(con, items):
    import report as R
    cats, subs = {}, {}
    for r in items:
        c, s = r["category"] or "기타", r["subtag"] or "기타"
        cats[c] = cats.get(c, 0) + 1
        subs.setdefault(c, {})[s] = subs.setdefault(c, {}).get(s, 0) + 1
    topic = "<option value=all>모두</option>"
    for c in sorted(cats, key=lambda c: R.CAT_ORDER.index(c) if c in R.CAT_ORDER else len(R.CAT_ORDER)):
        topic += f"<option value='c:{e(c)}'>{R.CAT_ICON.get(c, '📌')} {e(c)} ({cats[c]})</option>"
        for s, n in sorted(subs[c].items(), key=lambda kv: (-kv[1], kv[0])):
            topic += f"<option value='s:{e(c)}/{e(s)}'>&nbsp;&nbsp;└ {e(s)} ({n})</option>"
    return topic

def build(con):
    import report as R
    R.OUT.mkdir(exist_ok=True)
    items = rows(con)
    nv = sum(1 for r in items if r["kind"] == "video"); nd = sum(1 for r in items if r["done"])
    per = "".join(f"<option value={n}{' selected' if n == 20 else ''}>{n}개</option>" for n in (10, 20, 50, 100))
    body = (f"<h1>🎯 액션 — 직접 해봐야 할 것</h1><p class=meta>액션 {len(items)}개 (동영상 {nv} · 나의 의견 {len(items) - nv}) · 처리완료 {nd}개 · 표시한 최신순 · <a href='index.html'>🏠 홈</a> · "
            "동영상 액션은 영상 카드의 🎯 직접 해보기, 의견 액션은 '나의 의견' 아래 💬 의견 action 버튼으로 표시합니다</p>")
    import action_report as ARH
    body += "<p><a href='action_report_list.html'>📑 만들어진 액션 보고서 모아 보기 ›</a></p>" + ARH.how_block()
    import action_report as AR
    reps = {r['video_id']: r for r in con.execute('SELECT * FROM action_reports')}
    states = [AR.state(reps.get(r['video_id'])) for r in items]
    n_rep, n_wait = states.count('done'), states.count('wait')
    if items:
        who_opts = "<option value=all>모두</option>" + "".join(
            f"<option value='{e(v)}'>{e(lbl)} ({sum(1 for r in items if (r.get('who') or '') == v)})</option>" for v, lbl in AUTH.who_options(con, [r.get("who") for r in items])
        )
        body += (f"<div class=bar><label>🏷️ 주제 <select id=f-topic>{_options(con, items)}</select></label>"
                 f"<label>🧩 Action Type <select id=f-type><option value=all>모두 ({len(items)})</option><option value=video>🎬 동영상 ({nv})</option><option value=opinion>💬 나의 의견 ({len(items) - nv})</option></select></label>"
                 f"<label>✅ Action Done <select id=f-done><option value=all>모두 ({len(items)})</option><option value=yes>처리완료 ({nd})</option><option value=no>처리 전 ({len(items) - nd})</option></select></label>"
                 f"<label>👤 Who <select id=f-who>{who_opts}</select></label>"
                 f"<label>📑 액션 보고서 <select id=f-report><option value=all>모두 ({len(items)})</option><option value=yes>있는 것 ({n_rep})</option><option value=no>없는 것 ({len(items) - n_rep})</option><option value=wait>생성 대기 ({n_wait})</option></select></label>"
                 f"<label>📄 한 페이지 <select id=f-per>{per}</select></label></div>"
                 "<p class=meta id=ac-info></p><div class=pager id=pg-top></div>" + "".join(_item(r, reps.get(r['video_id'])) for r in items) + "<div class=pager id=pg-bot></div>" + JS)
    else: body += "<p class=meta>아직 표시한 액션이 없습니다. 영상 카드 맨 아래 '🎯 직접 해보기' 또는 '💬 의견 action' 버튼을 누르세요.</p>"
    (R.OUT / "actions.html").write_text(R.page("액션", O.LIST_CSS + CSS + body, "🎯"), encoding="utf-8")

if __name__ == "__main__":
    build(D.connect()); print("reports/actions.html 생성")
