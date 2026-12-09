"""TODO 페이지(reports/todo.html): 나중에 만들 것. 내용은 todo_data.ITEMS(git), 의견·액션은 'todo:<key>' 로 DB 에 저장한다.
항목마다 🎯 직접 해보기(액션 페이지에서 메모·Action Done·보고서 요청), 💬 나의 의견(다음 새벽에 AI 의견), 💬 의견 action 을 쓸 수 있다.
표 todos 는 의견·액션 목록이 제목을 알 수 있게 build 때 코드의 항목을 옮겨 적은 사본이다."""
import re
from html import escape as e
import todo_data

PREFIX = "todo:"
PAGE = "todo.html"


def get(vid):
    """'todo:<key>' → 항목. 없으면 None."""
    return next((x for x in todo_data.ITEMS if PREFIX + x["key"] == vid), None)


def sync(con):
    for x in todo_data.ITEMS:
        con.execute("""INSERT INTO todos(id,title,category,summary,created,updated,llm) VALUES(?,?,?,?,?,?,?)
                       ON CONFLICT(id) DO UPDATE SET title=excluded.title, category=excluded.category, summary=excluded.summary, created=excluded.created, updated=excluded.updated, llm=excluded.llm""",
                    (PREFIX + x["key"], x["title"], x["category"], x["summary"], x["created"], x["updated"], x["llm"]))
    con.commit()


def plain(x):
    """AI 에게 주는 본문 글(태그 제거)."""
    return " ".join(re.sub(r"<[^>]+>", " ", x["body"]).replace("&gt;", ">").split())


STATE = {"none": "📝 적어 둠", "marked": "🎯 직접 해볼 것", "done": "✅ 처리완료"}


def _state(con, vid):
    r = con.execute("SELECT on_flag, done, done_at, plan FROM actions WHERE video_id=?", (vid,)).fetchone()
    if not r or not r["on_flag"]: return "none", "", (r["plan"] or "") if r else ""
    return ("done", (r["done_at"] or "")[:10], r["plan"] or "") if r["done"] else ("marked", "", r["plan"] or "")


def build(con):
    import auth as AUTH, report as R, listfilter as LF, opinions as O
    sync(con)
    items = sorted(todo_data.ITEMS, key=lambda x: x["created"], reverse=True)
    states = {x["key"]: _state(con, PREFIX + x["key"]) for x in items}
    vwho = AUTH.who_of_videos(con)
    body = (f"<h1>📝 TODO — 나중에 만들 것</h1><p class=meta>모두 {len(items)}개 · <a href='index.html'>🏠 홈</a> · <a href='actions.html'>🎯 액션</a> · <a href='opinions.html'>💬 나와 AI 의견</a></p>"
            "<p class=meta>🎯 직접 해보기를 누르면 액션 페이지에 올라가며, 거기서 메모·Action Done(처리완료)·별도 보고서 요청을 합니다. 나의 의견을 저장하면 다음 새벽 실행에서 AI 의견이 달립니다. 상태 표시는 페이지를 만든 때의 값입니다.</p>")
    body += LF.bar([("state", "🚦 상태", [(k, v) for k, v in STATE.items()]),
                    ("cat", "🏷️ 분류", LF.counted(x["category"] for x in items)),
                    ("llm", "🤖 작성 AI", LF.counted(x["llm"] for x in items)),
                    ("who", "👤 Who", AUTH.who_options(con, [w for x in items for w in vwho.get(PREFIX + x["key"], ())]))], date_label="적은 날")
    for x in items:
        vid = PREFIX + x["key"]; st, when, plan = states[x["key"]]
        on = st != "none"
        log = "".join(f"<li><b>{e(d)}</b> {e(t)}</li>" for d, t in x["log"])
        body += (f"<section class=card id='t-{e(x['key'])}'{LF.item(x['created'], state=st, cat=x['category'], llm=x['llm'], who=sorted(vwho.get(vid, ())))}><h3>{e(x['title'])}</h3>"
                 f"<div class=meta><span class=chip>{e(x['category'])}</span><span class=chip>{STATE[st]}{' ' + e(when) if when else ''}</span> 📅 적은 날 {e(x['created'])} · 고친 날 {e(x['updated'])} · 🤖 {e(x['llm'])}</div>"
                 f"<p><b>{e(x['summary'])}</b></p><details><summary>내용 펼치기</summary>{x['body']}<h4>적은 기록</h4><ul>{log}</ul></details>"
                 f"<div class=act-row><textarea class=act-plan data-vid='{e(vid)}' rows=2 placeholder='무엇을 직접 해볼 것인가? 직접해보기를 누르면 이 내용이 저장됩니다.'>{e(plan)}</textarea>"
                 f"<button type=button class='act-btn{' on' if on else ''}' data-vid='{e(vid)}' aria-pressed={'true' if on else 'false'}>"
                 f"{'🎯 직접 해볼 것 (표시됨)' if on else '🎯 직접 해보기'}</button> <span class='act-msg meta'></span><a class=meta href='actions.html' style='margin-left:8px'>액션 페이지 ›</a></div>"
                 f"{O.box(con, vid, False, what='이 항목')}</section>")
    R.write_article("todo", "TODO", O.OP_CSS + body + LF.tail() + O.OP_JS, "📝", con, llm="Claude Sonnet 5.5", code=["todo.py", "todo_data.py"])
