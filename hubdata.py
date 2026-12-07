"""공용 데이터 DB market-data-hub (~/market-data-hub) 를 통해 시세를 받는다.

- 야후·FRED·한국은행 ECOS 는 hub 가 받아 저장한다(다른 프로젝트가 방금 받았으면 다시 받지 않는다).
- 값은 지금처럼 data/watchlater.db 에 저장한다 — 서비스 서버(psncs)는 그 DB 의 백업만으로 페이지를 만든다.
- 개발 서버는 watchlater.db 와 hub 양쪽에 저장한다. 서비스 서버(역할 service)는 hub 가 있어도 쓰지 않는다.
- hub 가 없는 컴퓨터(이 공개 저장소를 받은 사람)나 hub 가 못 받은 때에는 None 을 돌려주고, 부른 쪽이 직접 받는다.

위치: 환경변수 MARKET_DATA_HUB_DIR (기본 ~/market-data-hub). YT_NO_HUB=1 이면 쓰지 않는다.
"""
import datetime, os, pathlib, re, sys, threading
import netfail

PROJECT = "yt-watcher-later"
MAX_AGE = datetime.timedelta(hours=1)
ROOT = pathlib.Path(__file__).resolve().parent
_local = threading.local()      # sqlite 연결은 스레드마다 하나 (indicators 가 여러 스레드로 받는다)


def _module():
    if os.environ.get("YT_NO_HUB"): return None
    import role
    if role.raw_role()[0] == "service": return None          # 서비스 서버는 data/watchlater.db 만으로 서비스한다
    folder = pathlib.Path(os.environ.get("MARKET_DATA_HUB_DIR") or pathlib.Path.home() / "market-data-hub")
    if not (folder / "market_data_hub").is_dir(): return None
    if str(folder) not in sys.path: sys.path.append(str(folder))
    try:
        import market_data_hub
    except ImportError:
        return None
    return market_data_hub


def hub():
    """Hub 객체. 없으면 None."""
    m = _module()
    if m is None: return None
    path = str(m.default_db())
    cache = _local.__dict__.setdefault("hubs", {})
    if path not in cache: cache[path] = m.Hub(PROJECT, path)
    return cache[path]


def rows(source, key):
    """[{date, 값 필드…}] (오래된 순). hub 가 없거나 새로 받지 못하면 None → 직접 받는다."""
    try:
        h = hub()
        if h is None: return None
        found = h.price(*key.split(":", 1), max_age=MAX_AGE) if source == "yahoo" else h.series(source, key, MAX_AGE)
        if found.stale:
            print(f"  hub: {source} {key} 를 새로 받지 못해 직접 받습니다", file=sys.stderr); netfail.record(f"hub:{source}", RuntimeError("hub 가 새로 받지 못함"), key); return None
        return found.rows
    except Exception as ex:
        print(f"  hub: {source} {key} 실패({type(ex).__name__}: {str(ex)[:80]}) — 직접 받습니다", file=sys.stderr)
        netfail.record(f"hub:{source}", ex, key)
        return None


def _days(a, b):
    return (datetime.date.fromisoformat(b) - datetime.date.fromisoformat(a)).days


def series(source, key, since=None, field="value"):
    """[(YYYY-MM-DD, 값)] 또는 None."""
    found = rows(source, key)
    if found is None: return None
    out = [(r["date"], r[field]) for r in found if field in r]
    if since is None: return out
    first = next((i for i, (d, _) in enumerate(out) if d >= since), len(out))
    # FRED 처럼, 월·분기·연 자료는 since 가 속한 기간의 값도 포함한다
    if source == "fred" and 0 < first < len(out) and out[first][0] != since and _days(out[first - 1][0], out[first][0]) > 7: first -= 1
    return out[first:]


def yahoo_daily(symbol, since):
    """일별 종가(분할 반영, 배당 미조정) — 한국 주식(.KS/.KQ)·미국 티커는 hub 의 주가, 그 밖(지수·환율·선물·코인)은 지수 시계열."""
    if m := re.fullmatch(r"(\d{6})\.(KS|KQ)", symbol): return series("yahoo", f"KR:{m[1]}", since, "close")
    if re.fullmatch(r"[A-Z]{1,5}(-[A-Z])?", symbol): return series("yahoo", f"US:{symbol}", since, "close")
    return series("yahoo_index", symbol, since)


def install_krx():
    """KRX 정보데이터시스템 요청(로그인 포함)을 hub 의 공용 관문으로. hub 가 없으면 아무것도 하지 않는다."""
    try:
        if _module() is None: return
        from market_data_hub import krx
        krx.install(PROJECT)
    except Exception as ex:
        print(f"  hub: KRX 관문 설치 실패({type(ex).__name__}) — 보호 없이 접속합니다", file=sys.stderr)


def catalog():
    """hub 의 지표 목록에 올릴 이 프로젝트의 지표 전부: (키, 이름, 분류, 단위, 출처, 심볼, 설명). 값이 있는 지표의 행은 importers.yt 가 쓰는 모양과 같다."""
    import db as D
    con = D.connect()
    try:
        rows = [(r["name"], r["name"], r["category"], r["unit"], r["source"], r["symbol"], r["description"])
                for r in con.execute("SELECT name,category,unit,source,symbol,description FROM indicators")]
        for prefix, table, group in (("leading", "leading_meta", "leading"), ("delinq", "delinq_meta", "delinq")):
            if con.execute("SELECT 1 FROM sqlite_master WHERE name=?", (table,)).fetchone():
                rows += [(f"{prefix}:{r['sid']}", r["name"], group, r["unit"], r["source"], r["symbol"], None) for r in con.execute(f"SELECT * FROM {table}")]
        return rows
    finally: con.close()


def publish():
    """watchlater.db 의 지표 목록·지표값·선행지표·연체율 장기 자료·연구용 시세를 hub 에도 올린다(바뀐 것만). hub 가 없으면 None."""
    h = hub()
    if h is None: return None
    from market_data_hub import aliases, importers
    n = importers.yt(h, ROOT)
    try:
        import delinq_fetch; n += delinq_fetch.publish(h)       # '연체율' 사례의 장기 시계열
    except Exception as ex: print(f"  hub: 연체율 장기 자료 반영 실패({type(ex).__name__}: {str(ex)[:80]})", file=sys.stderr)
    try: n += h.put_indicators(PROJECT, catalog())            # 값이 아직 없는 지표의 정의까지 (값이 생기면 위에서 쌓인다)
    except Exception as ex: print(f"  hub: 지표 목록 반영 실패({type(ex).__name__}: {str(ex)[:80]})", file=sys.stderr)
    aliases.rebuild(h)
    return n
