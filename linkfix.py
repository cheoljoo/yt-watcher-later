"""AI(agy 의 웹 검색)가 출처로 적는 Google 중계 주소(…/grounding-api-redirect/…)를 원문 주소로 바꾼다.
중계 주소는 시간이 지나면 열리지 않을 수 있다. AI 결과를 저장할 때(work.py submit) 바꾸고, 그때 못 바꾼 것은 work.py finish 가 다시 시도한다.
원문 주소를 못 얻으면 중계 주소를 그대로 둔다(출처를 지우지 않음)."""
import re, urllib.error, urllib.parse, urllib.request
import netfail

PAT = re.compile(r"https://vertexaisearch\.cloud\.google\.com/grounding-api-redirect/[A-Za-z0-9_\-=]+")
_CACHE = {}

class _NoFollow(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a): return None          # 원문 사이트는 열지 않고 Location 만 읽는다

def resolve(url):
    """중계 주소 -> 원문 주소. 못 얻으면 None."""
    if url not in _CACHE:
        loc = None
        try: urllib.request.build_opener(_NoFollow).open(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=15)
        except urllib.error.HTTPError as e:
            if 300 <= e.code < 400: loc = e.headers.get("Location")
        except Exception as ex: netfail.record(url, ex, "검색 중계 주소 풀기")
        if loc:
            try: loc = loc.encode("latin-1").decode("utf-8")      # 한글 주소가 그대로 온 경우
            except UnicodeError: pass
            loc = urllib.parse.quote(loc, safe=":/?#[]@!$&'*+,;=%-._~()")
        _CACHE[url] = loc if loc and loc.startswith(("http://", "https://")) and not PAT.match(loc) else None
    return _CACHE[url]

def fix_text(s):
    return PAT.sub(lambda m: resolve(m.group(0)) or m.group(0), s)

def fix(obj):
    """문자열·목록·사전 안의 중계 주소를 모두 바꾼 새 값."""
    if isinstance(obj, str): return fix_text(obj)
    if isinstance(obj, list): return [fix(x) for x in obj]
    if isinstance(obj, dict): return {k: fix(v) for k, v in obj.items()}
    return obj

def sweep(con):
    """DB 에 남아 있는 중계 주소를 바꾼다. (바꾼 칸 수, 남은 칸 수)."""
    done = left = 0
    for (t,) in con.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'").fetchall():
        for col in [r[1] for r in con.execute(f'PRAGMA table_info("{t}")')]:
            if col == "transcript": continue
            for rid, v in con.execute(f'SELECT rowid, "{col}" FROM "{t}" WHERE "{col}" LIKE \'%grounding-api-redirect/%\'').fetchall():
                if not isinstance(v, str): continue
                new = fix_text(v)
                if new != v:
                    con.execute(f'UPDATE "{t}" SET "{col}"=? WHERE rowid=?', (new, rid)); done += 1
                if PAT.search(new): left += 1
    con.commit()
    return done, left
