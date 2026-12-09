"""홈·일일 리포트 문장 형광펜(표 text_markers): 선택/색상 변경/삭제, API JSON, 형광펜 모음 페이지(reports/markers.html).

- 홈(index.html)과 일일 리포트(<날짜>.html)의 항목(data-hl-item) 안에서 글을 드래그해 놓으면 형광펜 색 고르기 막대가 뜬다.
- 색을 고르면 선택된 문장의 item_key · 글 · 앞뒤 문맥 · 오프셋을 DB(text_markers)에 저장한다(AI가 처리하지 않음).
- 이미 칠한 형광펜을 누르면 색을 바꾸거나 지울 수 있다.
- reports/markers.html 에서 모든 형광펜을 색·종류·기간·페이지당 개수·검색어로 걸러 모아 본다."""
import json, re
from html import escape as e
import auth as AUTH
import db as D
import opinions as OPN

MAX_QUOTE = 2000

# 색 키 -> (표시 이름, 라이트 배경, 다크 배경, 강조 테두리)
COLORS = {
    "yellow": ("💛 노랑", "#fff3a3", "rgba(250,204,21,.34)", "#d9a300"),
    "green":  ("💚 초록", "#c3f7c8", "rgba(74,222,128,.30)", "#2f9e44"),
    "pink":   ("🩷 분홍", "#ffd0e4", "rgba(244,114,182,.32)", "#d6336c"),
    "blue":   ("💙 파랑", "#c8e4ff", "rgba(96,165,250,.32)", "#1971c2"),
    "orange": ("🧡 주황", "#ffdcb8", "rgba(251,146,60,.32)", "#e8590c"),
}

KINDS = [
    ("video", "🎬 영상"),
    ("check", "✅ 확인 항목"),
    ("daynews", "📰 큰 경제 사건"),
    ("rich", "💰 부자들"),
    ("macro", "🧭 매크로"),
    ("opinion", "💬 의견"),
    ("ar", "📑 액션 보고서"),
    ("other", "📌 기타"),
]
KIND_MAP = dict(KINDS)


def kind_of(item_key):
    k = str(item_key or "").split(":", 1)[0]
    return k if k in KIND_MAP else "other"


def all_json(con):
    return [dict(r) for r in con.execute("SELECT m.*, a.email AS who FROM text_markers m LEFT JOIN accounts a ON a.id=m.account_id ORDER BY m.created_at DESC, m.rowid DESC")]


def save(con, item_key, payload_json):
    """형광펜 생성 또는 색 변경. 반환 (ok, 메시지)."""
    try:
        d = json.loads(payload_json or "{}")
    except Exception:
        return False, "요청 형식이 잘못됐습니다"
    mid = str(d.get("mid") or "")
    color = str(d.get("color") or "")
    if not re.fullmatch(r"[0-9a-f]{32}", mid): return False, "형광펜 번호가 잘못됐습니다"
    if color not in COLORS: return False, "지원하지 않는 형광펜 색입니다"
    now = OPN.now()
    uid = str(d.get("uid") or "") or AUTH.current_uid()
    cur = con.execute("SELECT id FROM text_markers WHERE id=?", (mid,)).fetchone()
    if cur:
        con.execute("UPDATE text_markers SET color=?, updated_at=?, account_id=COALESCE(?, account_id) WHERE id=?", (color, now, uid, mid))
        con.commit()
        return True, "형광펜 색을 바꿨습니다"
    item_key = str(item_key or "").strip()
    quote = str(d.get("quote") or "").strip()
    if not item_key: return False, "대상 항목이 비어 있습니다"
    if not quote: return False, "선택한 글이 비어 있습니다"
    if len(quote) > MAX_QUOTE: return False, f"형광펜은 {MAX_QUOTE}자까지 저장할 수 있습니다"
    page = str(d.get("page") or "")[:80]
    title = str(d.get("item_title") or "")[:300]
    url = str(d.get("item_url") or "")[:300]
    prefix = str(d.get("prefix") or "")[-40:]
    suffix = str(d.get("suffix") or "")[:40]
    try:
        s_off = max(0, int(d.get("start_off") or 0))
        e_off = max(s_off, int(d.get("end_off") or s_off))
    except (TypeError, ValueError):
        s_off, e_off = 0, len(quote)
    con.execute(
        """INSERT INTO text_markers(id,page,item_key,item_title,item_url,color,quote,prefix,suffix,start_off,end_off,created_at,updated_at,account_id)
           VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (mid, page, item_key, title, url, color, quote, prefix, suffix, s_off, e_off, now, now, uid))
    con.commit()
    return True, "형광펜을 저장했습니다"


def delete(con, mid):
    mid = str(mid or "")
    if not re.fullmatch(r"[0-9a-f]{32}", mid): return False, "형광펜 번호가 잘못됐습니다"
    cur = con.execute("DELETE FROM text_markers WHERE id=?", (mid,))
    con.commit()
    if not cur.rowcount: return False, "이미 삭제되었거나 알 수 없는 형광펜입니다"
    return True, "형광펜을 지웠습니다"


def _mark_css():
    light = "".join(f"mark.hl-{k}{{background:{v[1]}}}" for k, v in COLORS.items())
    dark = "".join(f"mark.hl-{k}{{background:{v[2]}}}" for k, v in COLORS.items())
    return (
        "<style>"
        "mark.hl-m{color:inherit;border-radius:3px;padding:1px 0;cursor:pointer}"
        + light +
        f"@media(prefers-color-scheme:dark){{{dark}}}"
        ".hl-pop{position:fixed;z-index:95;display:none;align-items:center;gap:6px;padding:6px 10px;border-radius:99px;"
        "border:1px solid var(--bd);background:var(--card);box-shadow:0 4px 16px rgba(0,0,0,.22)}"
        ".hl-sw{width:24px;height:24px;border-radius:50%;border:2px solid rgba(0,0,0,.18);cursor:pointer;padding:0}"
        ".hl-sw.cur{outline:2px solid var(--ac);outline-offset:2px}"
        ".hl-del,.hl-cls{font:inherit;font-size:12px;border:1px solid var(--bd);border-radius:99px;padding:2px 8px;background:transparent;color:inherit;cursor:pointer}"
        ".hl-del{border-color:#e03131;color:#e03131}"
        ".hl-toast{position:fixed;left:50%;bottom:22px;transform:translateX(-50%);z-index:96;display:none;"
        "padding:6px 14px;border-radius:99px;background:var(--fg);color:var(--bg);font-size:13px;box-shadow:0 2px 10px rgba(0,0,0,.25)}"
        ".hl-tip{position:fixed;z-index:97;pointer-events:none;display:none;padding:3px 9px;border-radius:8px;"
        "background:#1e1e24;color:#fff;font-size:12px;box-shadow:0 3px 10px rgba(0,0,0,.28);white-space:nowrap}"
        "</style>"
    )


def assets(page_key):
    """홈·일일 리포트에 붙이는 형광펜 CSS + 플로팅 색상 선택기 + 복원/저장 JS."""
    swatches = "".join(
        f"<button type=button class=hl-sw data-c='{k}' title='{e(v[0])}' aria-label='{e(v[0])}' style='background:{v[1]}'></button>"
        for k, v in COLORS.items()
    )
    return (
        AUTH.JS + _mark_css()
        + f"<div id=hl-pop class=hl-pop role=dialog aria-label='형광펜 색 선택' onmousedown='event.preventDefault()' ontouchstart='event.stopPropagation()'>"
        + swatches
        + "<button type=button class=hl-del hidden>지우기</button>"
        + "<button type=button class=hl-cls title='닫기' aria-label='닫기'>✕</button></div>"
        + "<div id=hl-toast class=hl-toast></div>"
        + "<div id=hl-tip class=hl-tip></div>"
        + f"<script>(function(){{var PAGE={json.dumps(str(page_key))};"
        + r"""
var API=location.pathname.indexOf('/action_reports/')>=0?'../api/':'api/',SKIP='script,style,svg,textarea,input,button,select,.op,.act-row,.oa-row,.hl-pop,.ck-star,.ck-msg';
var pop=document.getElementById('hl-pop'),delBtn=pop.querySelector('.hl-del'),clsBtn=pop.querySelector('.hl-cls'),toast=document.getElementById('hl-toast'),tip=document.getElementById('hl-tip');
var pending=null,editing=null,toastTm=null;
function note(msg){toast.textContent=msg;toast.style.display='block';clearTimeout(toastTm);toastTm=setTimeout(function(){toast.style.display='none'},2200)}
function post(path,body,cb){
  ytwlFetch(API+path,body)
   .then(function(p){if(p[0]==401){cb(false,'로그인이 필요합니다');return}cb(p[1].ok,p[1].message,p[1])})
   .catch(function(){cb(false,'저장 서버에 연결하지 못했습니다')});
}
function elOf(n){return n?(n.nodeType===3?n.parentElement:n):null}
function skipped(n){var el=elOf(n);return !!(el&&el.closest(SKIP))}
function nodesOf(root){
  var out=[];
  (function walk(n){
    if(n.nodeType===3){if(n.nodeValue)out.push(n);return}
    if(n.nodeType!==1||n.matches(SKIP))return;
    for(var c=n.firstChild;c;c=c.nextSibling)walk(c);
  })(root);
  return out;
}
function textOf(root){
  var ns=nodesOf(root),buf='',arr=[];
  for(var i=0;i<ns.length;i++){var l=ns[i].nodeValue.length;arr.push({node:ns[i],start:buf.length,end:buf.length+l});buf+=ns[i].nodeValue}
  return {text:buf,nodes:arr};
}
function locate(text,m){
  var q=m.quote||'';if(!q)return null;
  if(typeof m.start_off==='number'&&typeof m.end_off==='number'&&text.slice(m.start_off,m.end_off)===q)return[m.start_off,m.end_off];
  var ctx=(m.prefix||'')+q+(m.suffix||'');
  if(ctx.length>q.length){var ci=text.indexOf(ctx);if(ci>=0){var s=ci+(m.prefix||'').length;return[s,s+q.length]}}
  var idx=text.indexOf(q);if(idx<0)return null;
  var best=idx,dist=Math.abs(idx-(m.start_off||0)),pos=idx+1;
  while((pos=text.indexOf(q,pos))>=0){var d=Math.abs(pos-(m.start_off||0));if(d<dist){best=pos;dist=d}pos++}
  return[best,best+q.length];
}
function paintMark(root,m){
  var info=textOf(root),loc=locate(info.text,m);if(!loc)return false;
  var s=loc[0],e=loc[1];
  for(var i=0;i<info.nodes.length;i++){
    var it=info.nodes[i];if(it.end<=s||it.start>=e)continue;
    var lo=Math.max(0,s-it.start),hi=Math.min(it.node.nodeValue.length,e-it.start);
    if(hi<=lo)continue;
    var midNode=it.node;
    if(hi<midNode.nodeValue.length)midNode.splitText(hi);
    if(lo>0)midNode=midNode.splitText(lo);
    var mk=document.createElement('mark');mk.className='hl-m hl-'+m.color;mk.dataset.hlId=m.id;mk.dataset.hlColor=m.color;mk.dataset.who=m.who||'';
    mk.title=(m.who?'🖍️ '+m.who+' · ':'')+'누르면 색 바꾸기 / 지우기';
    midNode.parentNode.replaceChild(mk,midNode);mk.appendChild(midNode);
  }
  return true;
}
function unwrapMark(mid){
  tip.style.display='none';
  document.querySelectorAll('mark.hl-m[data-hl-id="'+mid+'"]').forEach(function(mk){
    var p=mk.parentNode;while(mk.firstChild)p.insertBefore(mk.firstChild,mk);p.removeChild(mk);p.normalize();
  });
}
function recolorMark(mid,color,who){
  document.querySelectorAll('mark.hl-m[data-hl-id="'+mid+'"]').forEach(function(mk){
    mk.className='hl-m hl-'+color;mk.dataset.hlColor=color;
    if(who){mk.dataset.who=who;mk.title='🖍️ '+who+' · 누르면 색 바꾸기 / 지우기'}
  });
}
function showTip(ev,who){tip.textContent='🖍️ '+(who||'작성자 미상');tip.style.display='block';
  tip.style.left=Math.min(window.innerWidth-(tip.offsetWidth||140)-8,ev.clientX+10)+'px';
  tip.style.top=Math.max(8,ev.clientY-32)+'px'}
document.addEventListener('mouseover',function(ev){var mk=ev.target.closest&&ev.target.closest('mark.hl-m');if(mk)showTip(ev,mk.dataset.who)});
document.addEventListener('mousemove',function(ev){if(tip.style.display==='block'){var mk=ev.target.closest&&ev.target.closest('mark.hl-m');showTip(ev,mk?mk.dataset.who:tip.textContent.replace(/^🖍️ /,''))}});
document.addEventListener('mouseout',function(ev){if(ev.target.closest&&ev.target.closest('mark.hl-m'))tip.style.display='none'});
function showPop(rect,editMid,curColor){
  editing=editMid||null;
  delBtn.hidden=!editing;
  pop.querySelectorAll('.hl-sw').forEach(function(b){b.classList.toggle('cur',!!editing&&b.dataset.c===curColor)});
  pop.style.display='flex';
  var pw=pop.offsetWidth||230,ph=pop.offsetHeight||38;
  var x=Math.max(8,Math.min(window.innerWidth-pw-8,(rect.left+rect.right)/2-pw/2));
  var y=rect.top-ph-8;if(y<8)y=Math.min(window.innerHeight-ph-8,rect.bottom+8);
  pop.style.left=x+'px';pop.style.top=y+'px';
}
function hidePop(){pop.style.display='none';pending=null;editing=null}
clsBtn.onclick=hidePop;
function captureSel(){
  var sel=window.getSelection();
  if(!sel||sel.isCollapsed||!sel.rangeCount)return;
  var range=sel.getRangeAt(0);
  if(skipped(range.startContainer)||skipped(range.endContainer))return;
  var a=elOf(range.startContainer).closest('[data-hl-item]'),b=elOf(range.endContainer).closest('[data-hl-item]');
  if(!a||a!==b)return;
  var info=textOf(a),s=null,e=null,q='';
  for(var i=0;i<info.nodes.length;i++){
    var it=info.nodes[i],nd=it.node,ln=nd.nodeValue.length;
    if(range.comparePoint(nd,0)<0&&nd!==range.startContainer)continue;
    if(range.comparePoint(nd,ln)>0&&nd!==range.endContainer)break;
    var lo=(nd===range.startContainer)?range.startOffset:0;
    var hi=(nd===range.endContainer)?range.endOffset:ln;
    if(hi>lo){q+=nd.nodeValue.slice(lo,hi);if(s===null)s=it.start+lo;e=it.start+hi}
  }
  if(!q||!q.trim()||s===null)return;
  var lead=q.length-q.trimStart().length,trail=q.length-q.trimEnd().length;
  s+=lead;e-=trail;q=q.trim();
  if(!q||e<=s)return;
  var rect=range.getBoundingClientRect();
  if(!rect||(rect.width===0&&rect.height===0))return;
  pending={itemEl:a,item_key:a.dataset.hlItem,item_title:a.dataset.hlTitle||'',item_url:a.dataset.hlUrl||'',
           quote:q,prefix:info.text.slice(Math.max(0,s-30),s),suffix:info.text.slice(e,e+30),start_off:s,end_off:e};
  showPop(rect,null,null);
}
document.addEventListener('mouseup',function(ev){if(pop.contains(ev.target))return;setTimeout(captureSel,10)});
document.addEventListener('touchend',function(ev){if(pop.contains(ev.target))return;setTimeout(captureSel,120)});
document.addEventListener('click',function(ev){
  if(pop.contains(ev.target))return;
  var mk=ev.target.closest&&ev.target.closest('mark.hl-m');
  if(mk){
    var sel=window.getSelection();
    if(sel&&!sel.isCollapsed&&sel.toString().trim())return;
    pending=null;
    showPop(mk.getBoundingClientRect(),mk.dataset.hlId,mk.dataset.hlColor);
    return;
  }
  if(!window.getSelection()||window.getSelection().isCollapsed)hidePop();
});
pop.querySelectorAll('.hl-sw').forEach(function(btn){
  btn.onclick=function(){
    var c=btn.dataset.c;
    if(editing){
      var mid=editing;
      post('marker',{id:'',text:JSON.stringify({mid:mid,color:c})},function(ok,msg,res){
        if(ok){recolorMark(mid,c,res&&res.who);note('✅ '+msg);hidePop()}else note('❌ '+msg);
      });
      return;
    }
    if(!pending)return;
    var snap=pending;
    var payload={page:PAGE,item_title:snap.item_title,item_url:snap.item_url,color:c,
                 quote:snap.quote,prefix:snap.prefix,suffix:snap.suffix,start_off:snap.start_off,end_off:snap.end_off};
    post('marker',{id:snap.item_key,text:JSON.stringify(payload)},function(ok,msg,res){
      if(ok){
        var mid=(res&&res.id)||'';
        if(mid)paintMark(snap.itemEl,{id:mid,color:c,who:(res&&res.who)||'',quote:snap.quote,prefix:snap.prefix,suffix:snap.suffix,start_off:snap.start_off,end_off:snap.end_off});
        try{window.getSelection().removeAllRanges()}catch(x){}
        note('✅ '+msg);hidePop();
      }else note('❌ '+msg);
    });
  };
});
delBtn.onclick=function(){
  if(!editing)return;
  var mid=editing;
  post('marker_delete',{id:mid},function(ok,msg){
    if(ok){unwrapMark(mid);note('✅ '+msg);hidePop()}else note('❌ '+msg);
  });
};
if(location.hash){
  try{
    var h=document.getElementById(decodeURIComponent(location.hash.slice(1)));
    if(h){var dt=h.closest('details');if(dt)dt.open=true;h.scrollIntoView()}
  }catch(x){}
}
var byItem={};
document.querySelectorAll('[data-hl-item]').forEach(function(el){
  var k=el.dataset.hlItem;(byItem[k]=byItem[k]||[]).push(el);
});
if(Object.keys(byItem).length){
  fetch(API+'markers').then(function(r){return r.ok?r.json():[]}).then(function(list){
    for(var i=list.length-1;i>=0;i--){
      var m=list[i],els=byItem[m.item_key];
      if(els)els.forEach(function(el){paintMark(el,m)});
    }
  }).catch(function(){});
}
})();</script>"""
    )


def _card_html(r):
    color = r["color"] if r["color"] in COLORS else "yellow"
    cname, _, _, border = COLORS[color]
    kind = kind_of(r["item_key"])
    klabel = KIND_MAP.get(kind, "📌 기타")
    when = (r["created_at"] or "").replace("T", " ")[:16]
    url = r["item_url"] or (f"{r['page']}.html" if r["page"] else "")
    title = r["item_title"] or r["item_key"]
    pre = f"<span class=meta>…{e(r['prefix'])}</span>" if r["prefix"] else ""
    suf = f"<span class=meta>{e(r['suffix'])}…</span>" if r["suffix"] else ""
    sws = "".join(
        f"<button type=button class='hl-sw{' cur' if k == color else ''}' data-c='{k}' title='{e(v[0])}' aria-label='{e(v[0])}' style='background:{v[1]}'></button>"
        for k, v in COLORS.items()
    )
    link = f"<a href='{e(url)}'>원래 위치 보기 ›</a>" if url else ""
    who = r.get("who") or ""
    who_html = f"<span class=chip>👤 {e(who)}</span>" if who else ""
    return (
        f"<section class='card mk-card' hidden data-id='{e(r['id'])}' data-c='{color}' data-k='{kind}' data-w='{e(who)}' data-d='{e((r['created_at'] or '')[:10])}' style='border-left:5px solid {border}'>"
        f"<div class=mk-head><span class='chip mk-badge'>{e(cname)}</span><span class=chip>{e(klabel)}</span>{who_html}"
        f"<b><span class=no></span>{e(title)}</b> <span class=meta>· {e(when)}</span></div>"
        f"<blockquote class=mk-quote>{pre}<mark class='hl-m hl-{color}'>{e(r['quote'])}</mark>{suf}</blockquote>"
        f"<div class=mk-foot><span class=mk-sws>{sws}</span>"
        f"<button type=button class=mk-del>🗑️ 삭제</button> {link} <span class='mk-msg meta'></span></div></section>"
    )


def build(con):
    """형광펜 모음 페이지(reports/markers.html): 색·종류·기간·개수·검색 필터."""
    import report as R
    rows = all_json(con)
    color_opts = "<option value=all>모두</option>" + "".join(
        f"<option value='{k}'>{e(v[0])}</option>" for k, v in COLORS.items()
    )
    kind_opts = "<option value=all>모두</option>" + "".join(
        f"<option value='{k}'>{e(label)}</option>" for k, label in KINDS
    )
    recent_opts = "<option value=all>모두</option>" + "".join(
        f"<option value={d}>{t}</option>" for d, t in ((7, "최근 1주일"), (30, "최근 1개월"), (90, "최근 3개월"), (365, "최근 1년"))
    )
    who_opts = "<option value=all>모두</option>" + "".join(
        f"<option value='{e(v)}'>{e(lbl)}</option>" for v, lbl in AUTH.who_options(con, [r.get("who") for r in rows])
    )
    per_opts = "".join(f"<option value={n}{' selected' if n == 20 else ''}>{n}개</option>" for n in (10, 20, 50, 100)) + "<option value=99999>모두</option>"
    items = "".join(_card_html(r) for r in rows)
    css = (
        OPN.LIST_CSS
        + _mark_css()
        + "<style>.mk-card{padding:12px 16px;margin:12px 0}.mk-head{display:flex;flex-wrap:wrap;gap:6px;align-items:center;font-size:14px}"
        + ".mk-quote{margin:8px 0;padding:8px 12px;border-radius:8px;background:var(--bg);font-size:14.5px;line-height:1.65}"
        + ".mk-foot{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin-top:6px}.mk-sws{display:inline-flex;gap:5px;align-items:center}"
        + ".mk-del{font:inherit;font-size:12.5px;padding:3px 10px;border-radius:8px;border:1px solid #e03131;background:transparent;color:#e03131;cursor:pointer}"
        + ".bar input[type=search]{font:inherit;padding:4px 10px;border:1px solid var(--bd);border-radius:8px;background:var(--card);color:var(--fg);width:170px}</style>"
    )
    body = (
        f"<h1>🖍️ 형광펜 모음</h1>"
        f"<p class=meta>홈·일일 리포트에서 드래그해 칠한 문장 모음 · 총 <span id=mk-tot>{len(rows)}</span>개 · "
        "<a href='index.html'>🏠 홈</a> · 글 안에서 드래그하면 색을 고를 수 있고, 칠한 글이나 여기서 색 변경·삭제를 할 수 있습니다</p>"
        f"<div class=bar><label>🎨 형광펜 색 <select id=f-color>{color_opts}</select></label>"
        f"<label>📂 종류 <select id=f-kind>{kind_opts}</select></label>"
        f"<label>👤 Who <select id=f-who>{who_opts}</select></label>"
        f"<label>📅 기간 <select id=f-recent>{recent_opts}</select></label>"
        f"<label>📄 한 페이지 <select id=f-per>{per_opts}</select></label>"
        f"<label>🔎 찾기 <input id=f-q type=search placeholder='단어·제목 검색'></label></div>"
        f"<p class=meta id=mk-info></p><div class=pager id=pg-top></div>"
        f"<div id=mk-list>{items}</div><div class=pager id=pg-bot></div><div id=hl-tip class=hl-tip></div>"
    )
    meta_js = json.dumps({
        "colors": {k: {"name": v[0], "bg": v[1], "border": v[3]} for k, v in COLORS.items()},
        "kinds": KIND_MAP,
    }, ensure_ascii=False)
    js = f"<script>(function(){{var META={meta_js};" + r"""
var API='api/',box=document.getElementById('mk-list'),tot=document.getElementById('mk-tot');
var fC=document.getElementById('f-color'),fK=document.getElementById('f-kind'),fW=document.getElementById('f-who'),fR=document.getElementById('f-recent'),fP=document.getElementById('f-per'),fQ=document.getElementById('f-q');
var info=document.getElementById('mk-info'),tip=document.getElementById('hl-tip'),pg=[document.getElementById('pg-top'),document.getElementById('pg-bot')],page=1,view=[],allRows=[];
function showTip(ev,who){if(!tip)return;tip.textContent='🖍️ '+(who||'작성자 미상');tip.style.display='block';
  tip.style.left=Math.min(window.innerWidth-(tip.offsetWidth||140)-8,ev.clientX+10)+'px';tip.style.top=Math.max(8,ev.clientY-32)+'px'}
document.addEventListener('mouseover',function(ev){var mk=ev.target.closest&&ev.target.closest('mark.hl-m');if(mk)showTip(ev,mk.dataset.who)});
document.addEventListener('mousemove',function(ev){if(tip&&tip.style.display==='block'){var mk=ev.target.closest&&ev.target.closest('mark.hl-m');showTip(ev,mk?mk.dataset.who:tip.textContent.replace(/^🖍️ /,''))}});
document.addEventListener('mouseout',function(ev){if(tip&&ev.target.closest&&ev.target.closest('mark.hl-m'))tip.style.display='none'});
function post(path,body,cb){
  ytwlFetch(API+path,body)
   .then(function(p){if(p[0]==401){cb(false,'로그인이 필요합니다');return}cb(p[1].ok,p[1].message)})
   .catch(function(){cb(false,'저장 서버에 연결하지 못했습니다')});
}
function kindOf(k){var p=String(k||'').split(':')[0];return META.kinds[p]?p:'other'}
function cutoff(days){var d=new Date();d.setDate(d.getDate()-days);return d.toISOString().slice(0,10)}
function el(tag,cls,txt){var n=document.createElement(tag);if(cls)n.className=cls;if(txt!==undefined)n.textContent=txt;return n}
function mkCard(r){
  var c=META.colors[r.color]?r.color:'yellow',cm=META.colors[c],k=kindOf(r.item_key),kl=META.kinds[k]||'📌 기타';
  var sec=el('section','card mk-card');sec.hidden=true;sec.dataset.id=r.id;sec.dataset.c=c;sec.dataset.k=k;sec.dataset.w=r.who||'';sec.dataset.d=(r.created_at||'').slice(0,10);
  sec.style.borderLeft='5px solid '+cm.border;
  var hd=el('div','mk-head');hd.appendChild(el('span','chip mk-badge',cm.name));hd.appendChild(el('span','chip',kl));if(r.who)hd.appendChild(el('span','chip','👤 '+r.who));
  var b=el('b');b.appendChild(el('span','no'));b.appendChild(document.createTextNode(r.item_title||r.item_key));hd.appendChild(b);
  hd.appendChild(el('span','meta',' · '+(r.created_at||'').replace('T',' ').slice(0,16)));sec.appendChild(hd);
  var bq=el('blockquote','mk-quote');
  if(r.prefix)bq.appendChild(el('span','meta','…'+r.prefix));
  var mk=el('mark','hl-m hl-'+c,r.quote);mk.dataset.who=r.who||'';mk.title=(r.who?'🖍️ '+r.who:'');bq.appendChild(mk);
  if(r.suffix)bq.appendChild(el('span','meta',r.suffix+'…'));
  sec.appendChild(bq);
  var ft=el('div','mk-foot'),sws=el('span','mk-sws');
  Object.keys(META.colors).forEach(function(ck){
    var sb=el('button','hl-sw'+(ck===c?' cur':''));sb.type='button';sb.dataset.c=ck;sb.title=META.colors[ck].name;sb.style.background=META.colors[ck].bg;
    sws.appendChild(sb);
  });
  ft.appendChild(sws);
  var db=el('button','mk-del','🗑️ 삭제');db.type='button';ft.appendChild(db);
  var url=r.item_url||(r.page?r.page+'.html':'');
  if(url){var a=el('a','','원래 위치 보기 ›');a.href=url;ft.appendChild(a)}
  ft.appendChild(el('span','mk-msg meta',''));sec.appendChild(ft);
  return sec;
}
function cards(){return [].slice.call(box.querySelectorAll('.mk-card'))}
function updateCounts(){
  var cs=cards(),cc={},kc={},wc={};
  cs.forEach(function(x){cc[x.dataset.c]=(cc[x.dataset.c]||0)+1;kc[x.dataset.k]=(kc[x.dataset.k]||0)+1;if(x.dataset.w)wc[x.dataset.w]=(wc[x.dataset.w]||0)+1});
  tot.textContent=cs.length;
  [].forEach.call(fC.options,function(o){o.textContent=(o.value==='all'?'모두':META.colors[o.value].name)+' ('+(o.value==='all'?cs.length:(cc[o.value]||0))+')'});
  [].forEach.call(fK.options,function(o){o.textContent=(o.value==='all'?'모두':META.kinds[o.value])+' ('+(o.value==='all'?cs.length:(kc[o.value]||0))+')'});
  [].forEach.call(fW.options,function(o){o.textContent=(o.value==='all'?'모두':o.value)+' ('+(o.value==='all'?cs.length:(wc[o.value]||0))+')'});
}
function apply(){
  var c=fC.value,k=fK.value,w=fW.value,r=fR.value,co=r==='all'?'':cutoff(+r),q=(fQ.value||'').trim().toLowerCase(),cs=cards();
  view=cs.filter(function(x){
    if(c!=='all'&&x.dataset.c!==c)return false;
    if(k!=='all'&&x.dataset.k!==k)return false;
    if(w!=='all'&&x.dataset.w!==w)return false;
    if(co&&x.dataset.d<co)return false;
    if(q){var tx=(x.querySelector('b').textContent+' '+x.querySelector('.mk-quote').textContent).toLowerCase();if(tx.indexOf(q)<0)return false}
    return true;
  });
  render();
}
function render(){
  var cs=cards(),per=+fP.value,n=view.length,pages=Math.max(1,Math.ceil(n/per));if(page>pages)page=pages;
  var a=(page-1)*per,b=Math.min(n,a+per),show=new Set(view.slice(a,b));
  cs.forEach(function(x){x.hidden=!show.has(x)});
  view.slice(a,b).forEach(function(x,i){x.querySelector('.no').textContent='#'+(a+i+1)+' '});
  info.textContent=n?('조건에 맞는 형광펜 '+n+'개 중 '+(a+1)+'–'+b+'번째 · '+page+'/'+pages+' 쪽'):(cs.length?'조건에 맞는 형광펜이 없습니다':'아직 표시한 형광펜이 없습니다. 홈이나 일일 리포트에서 문장을 드래그해 보세요.');
  pg.forEach(function(p){p.innerHTML='';if(pages<2)return;function btn(l,pn,dis,on){var q=document.createElement('button');q.textContent=l;q.disabled=dis;if(on)q.className='on';q.onclick=function(){page=pn;render();window.scrollTo(0,0)};p.appendChild(q)}
    btn('‹ 이전',page-1,page<=1);var lo=Math.max(1,page-3),hi=Math.min(pages,page+3);if(lo>1)btn('1',1,false,page===1);if(lo>2)p.appendChild(document.createTextNode('…'));
    for(var i=lo;i<=hi;i++)btn(String(i),i,false,i===page);if(hi<pages-1)p.appendChild(document.createTextNode('…'));if(hi<pages)btn(String(pages),pages,false,page===pages);btn('다음 ›',page+1,page>=pages)});
}
box.addEventListener('click',function(ev){
  var sw=ev.target.closest&&ev.target.closest('.hl-sw');
  if(sw){
    var sec=sw.closest('.mk-card'),mid=sec.dataset.id,nc=sw.dataset.c,m=sec.querySelector('.mk-msg');
    m.textContent='저장 중…';
    post('marker',{id:'',text:JSON.stringify({mid:mid,color:nc})},function(ok,msg){
      if(ok){
        sec.dataset.c=nc;sec.style.borderLeft='5px solid '+META.colors[nc].border;
        sec.querySelector('.mk-badge').textContent=META.colors[nc].name;
        var mk=sec.querySelector('mark.hl-m');mk.className='hl-m hl-'+nc;
        sec.querySelectorAll('.hl-sw').forEach(function(b){b.classList.toggle('cur',b.dataset.c===nc)});
        updateCounts();apply();
      }else m.textContent='❌ '+msg;
    });
    return;
  }
  var db=ev.target.closest&&ev.target.closest('.mk-del');
  if(db){
    var sec=db.closest('.mk-card'),mid=sec.dataset.id,m=sec.querySelector('.mk-msg');
    if(!confirm('이 형광펜을 지울까요?'))return;
    m.textContent='삭제 중…';
    post('marker_delete',{id:mid},function(ok,msg){
      if(ok){sec.remove();updateCounts();apply()}else m.textContent='❌ '+msg;
    });
  }
});
[fC,fK,fW,fR].forEach(function(s){s.onchange=function(){page=1;apply()}});
fP.onchange=function(){page=1;render()};
fQ.oninput=function(){page=1;apply()};
updateCounts();apply();
fetch(API+'markers').then(function(r){return r.ok?r.json():null}).then(function(list){
  if(!list)return;
  box.textContent='';
  list.forEach(function(r){box.appendChild(mkCard(r))});
  updateCounts();apply();
}).catch(function(){});
})();</script>"""
    (R.OUT / "markers.html").write_text(R.page("형광펜", css + body + AUTH.JS + js, "🖍️"), encoding="utf-8")
