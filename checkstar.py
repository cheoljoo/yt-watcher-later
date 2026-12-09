"""확인 항목의 중요 별표(표 check_stars): 버튼·표시·저장.

확인 항목 표(report.checks_table, report_extra._rows)의 행마다 button() 을 넣고, report.page() 가 ASSETS(모양·동작)를 붙인다.
페이지를 만든 뒤에 누른 별표는 브라우저가 api/check_stars 를 읽어 반영한다. 영상 별표(인상 깊은 영상, 표 stars)와는 별개다."""
import auth as AUTH
import db as D

_ON = None          # 한 페이지를 만드는 동안만 쓰는 캐시(report.page() 가 비운다)
_WHO = None


def reset():
    global _ON, _WHO
    _ON = None
    _WHO = None


def _load():
    global _ON, _WHO
    if _ON is None:
        con = D.connect()
        try:
            rows = con.execute("SELECT s.check_id, a.email FROM check_stars s LEFT JOIN accounts a ON a.id=s.account_id WHERE s.on_flag=1").fetchall()
            _ON = {r[0] for r in rows}
            _WHO = {r[0]: (r[1] or "") for r in rows}
        finally: con.close()


def on_ids():
    _load()
    return _ON


def who_of(cid):
    _load()
    return _WHO.get(cid, "")


def label(on):
    return "★ 중요" if on else "☆ 중요"


FILTER = [("y", "★ 별표"), ("n", "☆ 별표 없는 것")]      # 목록 페이지의 '별표' 선택 칸(모두는 선택 칸이 붙인다)


def flag(cid):
    """목록 행의 data-f-star 값. 브라우저에서 별표가 바뀌면 ASSETS 가 같은 속성을 고친다."""
    return "y" if cid in on_ids() else "n"


def button(cid):
    on = cid in on_ids()
    who = who_of(cid) if on else ""
    return (f"<br><button type=button class='ck-star{' on' if on else ''}' data-ck='{int(cid)}' aria-pressed={'true' if on else 'false'}>{label(on)}</button>"
            f"<span class='ck-who meta'>{(' 👤 ' + who) if who else ''}</span><span class='ck-msg meta'></span>")


def set_star(con, cid, on):
    if not (str(cid).isdigit() and con.execute("SELECT 1 FROM checks WHERE id=?", (int(cid),)).fetchone()):
        return False, "알 수 없는 확인 항목입니다(다시 분석되어 바뀌었을 수 있으니 새로 고쳐 주세요)"
    import opinions as O                # 표시 시각은 누른 때(inbox 로 늦게 반영해도) — opinions.at()
    con.execute("INSERT INTO check_stars(check_id,on_flag,on_at,account_id) VALUES(?,?,?,?) ON CONFLICT(check_id) DO UPDATE SET on_flag=excluded.on_flag, on_at=excluded.on_at, account_id=COALESCE(excluded.account_id, check_stars.account_id)",
                (int(cid), 1 if on else 0, O.now(), AUTH.current_uid()))
    con.commit()
    reset()
    return True, "별표를 달았습니다" if on else "별표를 뗐습니다"


def stars_json(con):
    return {str(r["check_id"]): ((r["who"] or True) if r["on_flag"] else False)
            for r in con.execute("SELECT s.*, a.email AS who FROM check_stars s LEFT JOIN accounts a ON a.id=s.account_id")}


ASSETS = AUTH.JS + """<style>
.ck-star{font:inherit;font-size:12px;white-space:nowrap;margin-top:4px;padding:1px 8px;border-radius:99px;border:1px solid var(--bd);background:transparent;color:inherit;cursor:pointer}
.ck-star.on{background:#f5b301;border-color:#f5b301;color:#222;font-weight:700}
tr.ck-on>td{background:rgba(245,179,1,.14)}.ck-msg{display:block;font-size:11px}
details.ck-done>summary{cursor:pointer}details.ck-done>summary h3{display:inline}
</style>
<script>(function(){
var API='api/';
function all(){return [].slice.call(document.querySelectorAll('.ck-star'))}
function counts(){[].forEach.call(document.querySelectorAll('.ck-count'),function(c){var n=c.closest('details,section').querySelectorAll('.ck-star.on').length;c.textContent=n?' · ★ 중요 '+n+'개':''})}
function paint(b,on,who){b.classList.toggle('on',on);b.setAttribute('aria-pressed',on?'true':'false');b.textContent=on?'★ 중요':'☆ 중요';var w=b.nextElementSibling;if(w&&w.classList.contains('ck-who'))w.textContent=(on&&typeof who==='string'&&who)?(' 👤 '+who):(on?w.textContent:'');var r=b.closest('tr');if(r){r.classList.toggle('ck-on',on);r.setAttribute('data-f-star',on?'y':'n')}}
function changed(refilter){document.dispatchEvent(new CustomEvent('ck-stars',{detail:{refilter:refilter}}))}      // 별표 선택 칸이 있는 목록이 듣는다
function same(id,on,who){all().forEach(function(b){if(b.dataset.ck===id)paint(b,on,who)});counts();changed(false)}      // 방금 누른 행은 숨기지 않는다(잘못 누른 것을 되돌릴 수 있게)      // 같은 항목이 한 페이지에 두 번 나와도 함께 바뀐다
all().forEach(function(b){paint(b,b.classList.contains('on'))});counts();
document.addEventListener('click',function(ev){var b=ev.target.closest&&ev.target.closest('.ck-star');if(!b)return;
 var id=b.dataset.ck,on=!b.classList.contains('on'),m=b.parentNode.querySelector('.ck-msg');m.textContent='저장 중…';
 ytwlFetch(API+'check_star',{id:id,on:on})
  .then(function(p){
   if(p[0]==401){m.textContent='❌ 로그인이 필요합니다';return}
   if(p[1].ok){same(id,on,p[1].who||'');m.textContent=''}else m.textContent='❌ '+p[1].message}).catch(function(){m.textContent='❌ 저장 서버에 연결하지 못했습니다'})});
fetch(API+'check_stars').then(function(r){return r.ok?r.json():null}).then(function(s){if(!s)return;all().forEach(function(b){var v=s[b.dataset.ck];paint(b,!!v,typeof v==='string'?v:'')});counts();changed(true)}).catch(function(){});
})();</script>"""
