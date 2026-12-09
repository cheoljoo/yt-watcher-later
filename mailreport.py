"""실행 결과 메일: 이번에 바뀐 것을 HTML(라이트/다크)로 요약하고 로그를 첨부해 보낸다. (표준 라이브러리만 사용)

  uv run mailreport.py                       # 마지막 갱신분(data/watchlater.db.bak → watchlater.db)을 보냄
  uv run mailreport.py --dry /tmp/m.html     # 보내지 않고 HTML 만 저장
  uv run mailreport.py --since '2026-01-01 01:00:00' --log logs/run-x.log --exit 0    # run_skill.sh 가 호출하는 모양

보내는 곳은 역할에 따라 다르다. 개발 서버는 회사 릴레이로 보내고, Gmail 설정(GMAIL_SENDER·GMAIL_APP_PASSWORD)이 있으면 같은 메일을 Gmail 로도 보낸다. 설정은 프로젝트 폴더의 .env (KEY=VALUE, 심볼릭 링크도 됨, git 에 올리지 않음)
  개발 서버(dev)    : 사내 SMTP 릴레이(인증 없음)   SMTP_HOST, SMTP_PORT(기본 25), MAIL_FROM, MAIL_TO
  서비스 서버(service): Gmail(SSL 465)             GMAIL_SENDER, GMAIL_APP_PASSWORD, GMAIL_TO(없으면 GMAIL_SENDER). MAIL_TO 는 쓰지 않음
  공통(선택)        : REPORT_URL(메일의 '리포트 열기' 링크)
개발 서버 메일에는 'AI 사용량'(claude·agy 토큰, 이번 실행이 쓴 5시간·7일 사용률; cronreport.py 의 기록)이 들어간다.
메일에는 '실행 환경'(sysinfo.py: 컴퓨터 이름, IP, 작업 폴더, git, 실행 계정)을 함께 적는다.
MAIL_TO 는 쉼표로 여러 명. 설정이 없으면 보내지 않고 넘어간다. 메일 실패는 실행 결과에 영향을 주지 않는다."""
import argparse, collections, datetime, gzip, html, json, os, pathlib, re, smtplib, sqlite3, subprocess, sys, time
from email.message import EmailMessage
import db as D, role

ROOT = pathlib.Path(__file__).resolve().parent
CONF_DIR = pathlib.Path.home() / ".config" / "yt-watcher-later"
ENV_FILE = ROOT / ".env"                                 # 메일 설정
LAST_HEAD = ROOT / "data" / "_mail" / "last_head"      # 지난 메일 때의 소스 커밋
LOG_LIMIT = 1024 * 1024                                  # 이보다 큰 첨부는 gzip
LIST_LIMIT = 30                                          # 본문의 목록 하나에 보여 줄 최대 건수
PROBLEM = re.compile(r"실패(?! 0)|오류|Traceback|Error\b|stalled|403 Forbidden|거부 [1-9]|네트워크 주의|값을 못 받은 지표")
UNSENT = ROOT / "data" / "_mail" / "unsent"             # 보내지 못한 메일(다음 메일 때 다시 보낸다)
SEND_TRIES = 3
SEND_WAIT = (10, 30)                                     # 재시도 사이 기다리는 초(DNS 가 잠깐 끊긴 경우)


def read_env(path):
    out = {}
    try: text = pathlib.Path(path).read_text(encoding="utf-8")
    except OSError: return out
    for line in text.splitlines():
        m = re.match(r"\s*(?:export\s+)?([A-Za-z_]\w*)\s*=(.*)", line)
        if m: out[m[1]] = m[2].strip().strip("'\"")
    return out


def secrets():
    """메일 본문·첨부에서 가려야 할 값들 (설정 파일의 키·비밀번호·토큰)."""
    values = set()
    for f in (ENV_FILE, CONF_DIR / "env"):
        values |= {v for k, v in read_env(f).items() if re.search(r"KEY|PASS|TOKEN|SECRET|_PW|PAT$", k, re.I)}
    try: values.add((CONF_DIR / "token").read_text(encoding="utf-8").strip())
    except OSError: pass
    return sorted((v for v in values if len(v) >= 6), key=len, reverse=True)


def redact(text, hide):
    for v in hide: text = text.replace(v, "***")
    return re.sub(r"(://[^/\s:@]+:)[^/\s@]+@", r"\1***@", text)


# ── DB 비교 ──
def table_rows(con, t):
    info = con.execute(f"PRAGMA table_info({t})").fetchall()
    cols = [r[1] for r in info]
    pk = [r[1] for r in sorted(info, key=lambda r: r[5]) if r[5]]
    rows = [dict(zip(cols, r)) for r in con.execute(f"SELECT * FROM {t}")]
    if pk: return {tuple(r[k] for k in pk): r for r in rows}, True
    return collections.Counter(tuple(r.values()) for r in rows), False


def same_row(old, new):
    """DB 에 칸만 새로 생긴 것(값이 비어 있음)은 변경으로 세지 않는다."""
    return all(old[k] == v if k in old else v in (None, 0) for k, v in new.items())


def diff_db(old, new):
    """{표: (새 행 목록, 바뀐 행 목록, 없어진 건수)}"""
    a, b = (sqlite3.connect(f"file:{p}?mode=ro", uri=True) for p in (old, new))
    names = lambda c: {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")}
    out = {}
    for t in sorted(names(b)):
        rows_b, keyed = table_rows(b, t)
        rows_a = table_rows(a, t)[0] if t in names(a) else ({} if keyed else collections.Counter())
        if keyed:
            added = [r for k, r in rows_b.items() if k not in rows_a]
            changed = [r for k, r in rows_b.items() if k in rows_a and not same_row(rows_a[k], r)]
            removed = sum(k not in rows_b for k in rows_a)
        else:
            added, changed, removed = list((rows_b - rows_a).elements()), [], sum((rows_a - rows_b).values())
        if added or changed or removed: out[t] = (added, changed, removed)
    a.close(); b.close()
    return out


def titles(new):
    con = sqlite3.connect(f"file:{new}?mode=ro", uri=True)
    out = {r[0]: (r[1] or r[0], r[2] or "") for r in con.execute("SELECT id, title, url FROM videos")}
    if con.execute("SELECT 1 FROM sqlite_master WHERE name='todos'").fetchone(): out.update({r[0]: ("TODO: " + (r[1] or r[0]), "") for r in con.execute("SELECT id, title FROM todos")})
    con.close()
    return out


# ── HTML ──
def esc(v, limit=300):
    s = " ".join(str(v or "").split())
    return html.escape(s[:limit] + ("…" if len(s) > limit else ""))


def link(url, text):
    return f'<a class="a" style="color:#1a5fd0" href="{html.escape(url)}">{text}</a>' if str(url).startswith(("http://", "https://")) else text


def small(text):
    return f'<div class="mut" style="color:#667085;font-size:13px">{text}</div>'


def section(title, items):
    if not items: return ""
    more = small(f"… 외 {len(items) - LIST_LIMIT}건") if len(items) > LIST_LIMIT else ""
    body = "".join(f'<div class="line" style="padding:8px 0;border-top:1px solid #e4e7ec">{i}</div>' for i in items[:LIST_LIMIT])
    return (f'<div class="card" style="background:#ffffff;border:1px solid #e4e7ec;border-radius:10px;padding:14px 16px;margin:0 0 12px">'
            f'<div style="font-weight:700;margin-bottom:6px">{html.escape(title)} ({len(items)})</div>{body}{more}</div>')


def environment(items):
    """sysinfo.collect() 결과 → '실행 환경' 칸."""
    if not items: return ""
    rows = "".join(f'<tr><td style="padding:4px 10px 4px 0;vertical-align:top;white-space:nowrap">{html.escape(k)}</td>'
                   f'<td style="padding:4px 0;word-break:break-all">{"<br>".join(html.escape(str(x)) for x in v)}</td></tr>' for k, v in items)
    return (f'<div class="card" style="background:#ffffff;border:1px solid #e4e7ec;border-radius:10px;padding:14px 16px;margin:0 0 12px">'
            f'<div style="font-weight:700;margin-bottom:6px">실행 환경</div><table style="font-size:13px;border-collapse:collapse">{rows}</table></div>')


def ai_usage(data):
    """cronreport.usage_rows() 결과 → 'AI 사용량' 칸(개발 서버)."""
    if not data: return ""
    run, rows = data
    cell = 'style="padding:4px 0 4px 12px;border-top:1px solid #e4e7ec;text-align:right;vertical-align:top"'
    head = "".join(f'<td {cell}><b>{t}</b></td>' for t in ("claude", "agy"))
    body = "".join(f'<tr><td style="padding:4px 0;border-top:1px solid #e4e7ec;vertical-align:top">{html.escape(r[0])}</td>' + "".join(f"<td {cell}>{html.escape(v)}</td>" for v in r[1:]) + "</tr>" for r in rows)
    return (f'<div class="card" style="background:#ffffff;border:1px solid #e4e7ec;border-radius:10px;padding:14px 16px;margin:0 0 12px">'
            f'<div style="font-weight:700;margin-bottom:6px">AI 사용량 (claude · agy)</div><table style="width:100%;font-size:13px;border-collapse:collapse"><tr><td></td>{head}</tr>{body}</table>'
            f'{small(f"실행 {html.escape(run)} · 사용률(%)에는 같은 계정의 다른 사용도 섞입니다. claude 와 agy 는 한도가 서로 달라 더하지 않습니다.")}</div>')


def net_card(data):
    """data = cronreport.net_rows() 결과 (점검 표, 실패 요약 글) 또는 None. 문제가 없으면 한 줄만."""
    if not data: return ""
    rows, text, bad = data
    if not bad: return small(f"🌐 네트워크 점검: 모두 정상 ({len(rows)}곳)" + (f" · {html.escape(text)}" if text else ""))
    trs = "".join(f'<tr><td style="padding:3px 10px 3px 0">{html.escape(n)}</td><td style="padding:3px 0">{"✅" if ok else "❌ " + html.escape(why)}</td></tr>' for n, ok, why in rows)
    return (f'<div class="card" style="background:#ffffff;border:1px solid #d9822b;border-radius:10px;padding:14px 16px;margin:0 0 12px">'
            f'<div style="font-weight:700;margin-bottom:6px">🌐 네트워크 문제가 있었습니다</div><table style="font-size:13px;border-collapse:collapse">{trs}</table>'
            + (f'<div style="margin-top:6px">{html.escape(text)}</div>' if text else "") + '</div>')


def build(diff, names, label, status, meta, problems, commits, report_url, env_items=None, usage=None, net=None):
    added = lambda t: diff.get(t, ([], [], 0))[0]
    touched = lambda t: diff.get(t, ([], [], 0))[0] + diff.get(t, ([], [], 0))[1]
    name = lambda vid: link(names.get(vid, (vid, ""))[1], esc(names.get(vid, (vid, ""))[0], 120))

    new_videos = added("videos")
    new_ids = {v["id"] for v in new_videos}
    videos = [name(v["id"]) + small(" · ".join(x for x in (esc(v.get("channel")), esc(v.get("owner")), esc(v.get("category")), esc(v.get("status"))) if x))
              + (f"<div>{esc(v.get('one_liner'))}</div>" if v.get("one_liner") else "") for v in new_videos]
    analyses = [name(r["video_id"]) + small(f"{esc(r.get('engine'))} · {esc(r.get('model'))}") + f"<div>{esc(r.get('one_liner'))}</div>"
                for r in added("analysis_runs") if r["video_id"] not in new_ids]
    opinions = [name(r["video_id"]) + (f"<div><b>나</b> {esc(r.get('my_opinion'))}</div>" if r.get("my_opinion") else "")
                + (f"<div><b>AI</b> {esc(r.get('ai_reply'), 500)}</div>" if r.get("ai_reply") else "") for r in touched("opinions")]
    comments = [f"<b>{esc(r.get('page'))}</b> · {esc(r.get('author'))}<div>{esc(r.get('body'))}</div>" + (f"<div><b>AI</b> {esc(r.get('ai_reply'), 500)}</div>" if r.get("ai_reply") else "") for r in touched("page_comments")]
    reports_ = [f"<b>{esc(r.get('title'))}</b>" + small(name(r['video_id'])) + f"<div>{esc(r.get('summary'), 500)}</div>" for r in touched('action_reports') if r.get('done_at')]
    marks = [name(r["video_id"]) + small(f"🎯 직접 해보기 {'켬' if r.get('on_flag') else '끔'} {esc(r.get('comment'))}") for r in touched("actions")]
    marks = [m + small("✅ Action Done") if r.get("done") else m for m, r in zip(marks, touched("actions"))]
    marks += [name(r["video_id"]) + small(f"💬 의견 action {'켬' if r.get('on_flag') else '끔'}{' · ✅ Action Done' if r.get('done') else ''} {esc(r.get('comment'))}") for r in touched("opinion_actions")]
    marks += [name(r["video_id"]) + small(f"⭐ 인상 깊은 영상 {'켬' if r.get('on_flag') else '끔'}") for r in touched("stars")]
    inputs = [f"{'✅' if r.get('ok') else '❌'} {esc(r.get('type'))} · {name(r.get('vid'))}" + small(f"{esc(r.get('ts'))} {esc(r.get('msg'))}") for r in added("inbox_applied")]
    judged = [f"<b>{esc(r.get('status'))}</b> {esc(r.get('what_to_check'))}" + small(name(r.get("video_id")) + (f" · 🤖 {esc(r.get('llm'))}" if r.get("llm") else "")) + f"<div>{esc(r.get('result'))}</div>"
              for r in touched("checks") if r.get("checked_at") and r.get("result")]
    marked = [name(r["video_id"]) + f"<div>{esc(r.get('note'))}</div>" for r in added("highlights")]

    counts = [("새 영상", len(videos)), ("분석", len(added("analysis_runs"))), ("입력 반영", len(inputs)), ("의견", len(opinions)), ("확인 판정", len(judged))]
    tiles = "".join(f'<td class="card" style="background:#ffffff;border:1px solid #e4e7ec;border-radius:10px;padding:10px;text-align:center">'
                    f'<div style="font-size:22px;font-weight:700">{n}</div>{small(k)}</td>' for k, n in counts)
    color = {"정상": "#067647", "확인 필요": "#b54708", "실패": "#b42318"}[status]
    table = "".join(f'<tr><td style="padding:2px 12px 2px 0">{html.escape(t)}</td><td style="padding:2px 10px;text-align:right">+{len(a)}</td>'
                    f'<td style="padding:2px 10px;text-align:right">~{len(c)}</td><td style="padding:2px 10px;text-align:right">-{r}</td></tr>' for t, (a, c, r) in diff.items())
    where = {"kr": "🇰🇷 한국", "world": "🌍 해외"}
    news = [f"<b>{where.get(r.get('region'), esc(r.get('region')))}</b> {link(r.get('url'), esc(r.get('title')))}" + small(f"{esc(r.get('date'))} · {esc(r.get('category'))} · {esc(r.get('source'))}")
            + f"<div>{esc(r.get('detail'), 500)}</div>" for r in sorted(touched("day_events"), key=lambda r: (r.get("date") or "", r.get("region") or ""))]
    body = net_card(net) + section("전날의 가장 큰 경제 사건", news) + ai_usage(usage) + "".join([
        section("확인이 필요한 로그", [esc(p, 400) for p in problems]),
        section("새 영상", videos), section("다시 분석한 영상", analyses), section("서비스 서버에서 받은 입력", inputs),
        section("의견", opinions), section("페이지 댓글", comments), section("액션 보고서", reports_), section("버튼(직접 해보기·의견 action·인상 깊은 영상)", marks), section("인상 깊었던 영상 추가", marked),
        section("확인 항목 판정", judged), section("새로 등록한 지표", [esc(r.get("name")) + small(esc(r.get("category"))) for r in added("indicators")]), section("소스 변경(커밋)", [esc(c) for c in commits]),
    ])
    if table:
        body += (f'<div class="card" style="background:#ffffff;border:1px solid #e4e7ec;border-radius:10px;padding:14px 16px;margin:0 0 12px">'
                 f'<div style="font-weight:700;margin-bottom:6px">DB 표별 변화 (+추가 ~수정 -삭제)</div><table style="font-size:13px;border-collapse:collapse">{table}</table></div>')
    else: body += small("DB 에 바뀐 내용이 없습니다.")
    body += environment(env_items)
    return f"""<!doctype html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="light dark"><meta name="supported-color-schemes" content="light dark">
<style>
:root{{color-scheme:light dark}}
@media (prefers-color-scheme: dark){{
 body,.page{{background:#101214!important;color:#e6e8eb!important}}
 .card{{background:#1a1d21!important;border-color:#30353b!important;color:#e6e8eb!important}}
 .line{{border-color:#30353b!important}} .mut{{color:#9aa4b2!important}} .a{{color:#7fb0ff!important}}
}}
</style></head>
<body class="page" style="margin:0;background:#f4f5f7;color:#1d2939;font:15px/1.55 -apple-system,'Malgun Gothic',sans-serif">
<div style="max-width:720px;margin:0 auto;padding:16px">
<div style="font-size:20px;font-weight:700">▶️ {html.escape(label)} YouTube 리포트 <span style="background:{color};color:#fff;border-radius:6px;padding:2px 8px;font-size:14px">{status}</span></div>
{small(html.escape(meta))}
{('<div style="margin:6px 0">' + link(report_url, '리포트 열기 →') + '</div>') if report_url else ''}
<table role="presentation" style="width:100%;border-spacing:6px;margin:8px -6px"><tr>{tiles}</tr></table>
{body}
{small('실행 로그는 첨부 파일에 있습니다.')}
</div></body></html>""", counts


# ── 모으기 / 보내기 ──
def new_commits():
    """지난 메일 이후의 커밋. 반환 (목록, 지금 HEAD)."""
    git = lambda *a: subprocess.run(["git", "-C", str(ROOT), *a], capture_output=True, text=True, timeout=30).stdout.strip()
    head = git("rev-parse", "HEAD")
    old = LAST_HEAD.read_text(encoding="utf-8").strip() if LAST_HEAD.exists() else ""
    log = git("log", "--format=%h %ad %s", "--date=short", f"{old}..{head}") if old else git("log", "-1", "--format=%h %ad %s", "--date=short")
    return log.splitlines(), head


def attachments(log, since, hide, tail=None):
    files = []
    if log: files.append((pathlib.Path(log), tail))
    if since:
        files += [(f, None) for f in sorted((ROOT / "logs").glob("*")) if f.name.startswith(("collect-", "agy-session-")) and f.stat().st_mtime >= since.timestamp()]
    out = []
    for f, n in files:
        try: text = f.read_text(encoding="utf-8", errors="replace")
        except OSError: continue
        if n: text = "\n".join(text.splitlines()[-n:]) + "\n"
        data = redact(text, hide).encode()
        name = f.name if f.suffix in (".log", ".txt") else f.name + ".txt"
        if len(data) > LOG_LIMIT: data, name = gzip.compress(data), name + ".gz"
        out.append((name, data))
    return out


def send(conf, service, subject, page, files):
    sender = conf.get("GMAIL_SENDER") if service else conf.get("MAIL_FROM")
    # 받는 곳은 역할마다 다르다: 개발 서버 MAIL_TO(회사), 서비스 서버 GMAIL_TO 없으면 GMAIL_SENDER(개인 Gmail). 두 서버가 같은 .env 를 써도 섞이지 않게 서비스 서버는 MAIL_TO 를 보지 않는다
    to = [x.strip() for x in ((conf.get("GMAIL_TO") or sender if service else conf.get("MAIL_TO")) or "").split(",") if x.strip()]
    need = ("GMAIL_SENDER", "GMAIL_APP_PASSWORD") if service else ("SMTP_HOST", "MAIL_FROM", "MAIL_TO")
    missing = [k for k in need if not conf.get(k)]
    if missing: print(f"메일 설정 없음({', '.join(missing)} — {ENV_FILE}) → 보내지 않음"); return False
    msg = EmailMessage()
    msg["Subject"], msg["From"], msg["To"] = subject, sender, ", ".join(to)
    msg.set_content("HTML 을 볼 수 있는 메일 프로그램으로 열어 주세요.")
    msg.add_alternative(page, subtype="html")
    for name, data in files:
        sub = "gzip" if name.endswith(".gz") else "octet-stream"
        if sub == "gzip": msg.add_attachment(data, maintype="application", subtype=sub, filename=name)
        else: msg.add_attachment(data.decode("utf-8", "replace"), subtype="plain", filename=name)
    if service:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=60) as s:
            s.login(sender, conf["GMAIL_APP_PASSWORD"].replace(" ", "")); s.send_message(msg)
    else:
        with smtplib.SMTP(conf["SMTP_HOST"], int(conf.get("SMTP_PORT") or 25), timeout=60) as s: s.send_message(msg)
    print(f"메일 보냄({'Gmail' if service else '사내 릴레이'}): 받는 사람 {len(to)}명 · 첨부 {len(files)}개 · {subject}")
    return True


def _send_retry(conf, gmail, subject, page, files):
    """일시적인 네트워크 오류(DNS 등)는 잠깐 기다렸다 다시. 설정이 없어 안 보낸 것(False)은 재시도하지 않는다."""
    last = None
    for i in range(SEND_TRIES):
        try: return send(conf, gmail, subject, page, files)
        except Exception as e:
            last = e
            if i < SEND_TRIES - 1: print(f"메일 발송 실패({'Gmail' if gmail else '사내 릴레이'}) {i + 1}/{SEND_TRIES}회: {e!r} — {SEND_WAIT[min(i, len(SEND_WAIT) - 1)]}초 뒤 다시"); time.sleep(SEND_WAIT[min(i, len(SEND_WAIT) - 1)])
    raise last


def smtp_relay_off():
    """사내 SMTP 릴레이 사용 중지 여부(YT_NO_SMTP=1 — 환경변수 또는 ~/.config/yt-watcher-later/run.env|env)."""
    for v in (os.environ.get("YT_NO_SMTP"), read_env(CONF_DIR / "run.env").get("YT_NO_SMTP"), read_env(CONF_DIR / "env").get("YT_NO_SMTP")):
        if str(v or "").strip().lower() in ("1", "true", "yes", "on"): return True
    return False


def _ways(conf, service):
    if service: return [True]
    ways = [] if smtp_relay_off() else [False]
    if conf.get("GMAIL_SENDER") and conf.get("GMAIL_APP_PASSWORD"): ways.append(True)
    return ways


def deliver(conf, service, subject, page, files):
    """서비스 서버는 Gmail 한 곳. 개발 서버는 회사 릴레이(YT_NO_SMTP=1 이면 건너뜀), 그리고 Gmail 설정이 있으면 Gmail 에도. 한쪽이 실패해도 다른 쪽은 보낸다. 반환: 한 곳이라도 보냈는지.
    둘 다 못 보냈으면(설정이 없는 경우는 제외) 메일을 data/_mail/unsent/ 에 저장해 다음 메일 때 다시 보낸다."""
    ways = _ways(conf, service)
    sent, failed = False, False
    for gmail in ways:
        try: sent = _send_retry(conf, gmail, subject, page, files) or sent
        except Exception as e:
            failed = True; print(f"메일 발송 실패({'Gmail' if gmail else '사내 릴레이'}): {e!r}")
            try:
                import netfail; netfail.record("smtp.gmail.com" if gmail else (conf.get("SMTP_HOST") or "smtp"), e, "결과 메일")
            except Exception: pass
    if failed and not sent: print(f"메일을 보내지 못해 저장했습니다: {save_unsent(subject, page)}")
    return sent


def save_unsent(subject, page):
    UNSENT.mkdir(parents=True, exist_ok=True)
    p = UNSENT / f"{datetime.datetime.now():%Y%m%d-%H%M%S}.json"
    p.write_text(json.dumps({"subject": subject, "page": page}, ensure_ascii=False), encoding="utf-8")
    return p


def resend_unsent(conf, service):
    """지난번에 못 보낸 메일을 지금 다시 보낸다(최대 5통, 오래된 것부터). 보낸 것은 지운다. 반환: 보낸 수."""
    n = 0
    for p in sorted(UNSENT.glob("*.json"))[:5] if UNSENT.exists() else []:
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
            if deliver_once(conf, service, "[재발송] " + d["subject"], d["page"]): p.unlink(); n += 1
        except Exception as e: print(f"못 보낸 메일 재발송 실패({p.name}): {e!r}")
    return n


def deliver_once(conf, service, subject, page):
    """저장했다 다시 보내는 메일용: 저장을 또 하지 않고 한 곳이라도 가면 성공."""
    ways = _ways(conf, service)
    ok = False
    for gmail in ways:
        try: ok = send(conf, gmail, subject, page, []) or ok
        except Exception as e: print(f"재발송 실패({'Gmail' if gmail else '사내 릴레이'}): {e!r}")
    return ok


def report(since=None, log=None, exit_code=0, dry=None, note=None, tail=None, started=None):
    """메일 하나를 만들어 보낸다. note: 로그 대신 문제 줄을 찾을 글(서비스 서버의 이번 결과). started: cron 작업의 시작 시각(없으면 since). since 와 달리 첨부 파일을 늘리지 않는다. 반환: 보냈는지."""
    service = role.raw_role()[0] == "service"
    conf, hide = read_env(ENV_FILE), secrets()
    start = datetime.datetime.fromisoformat(since) if since else None
    new, old = pathlib.Path(D.DB_PATH), pathlib.Path(str(D.DB_PATH) + ".bak")
    diff = diff_db(old, new) if old.exists() and new.exists() else {}
    text = note if note is not None else (pathlib.Path(log).read_text(encoding="utf-8", errors="replace") if log and pathlib.Path(log).exists() else "")
    problems = [redact(l, hide) for l in text.splitlines() if (l.startswith('{"event":"result"') and '"status":"SUCCESS"' not in l) or (PROBLEM.search(l) and not l.startswith('{"'))]
    pending = len(list(UNSENT.glob("*.json"))) if UNSENT.exists() else 0
    if pending: problems.append(f"지난번 결과 메일 {pending}통을 보내지 못했습니다(data/_mail/unsent/). 이 메일이 가면 이어서 다시 보냅니다")
    status = "실패" if exit_code else ("확인 필요" if problems else "정상")
    now = datetime.datetime.now()
    meta = f"{now:%Y-%m-%d %H:%M} 기준"
    begin = datetime.datetime.fromisoformat(started) if started else start
    if begin:   # 끝 = 메일을 보내는 시각
        m, s = divmod(max(0, int((now - begin).total_seconds())), 60)
        meta = f"cron 시작 {begin:%Y-%m-%d %H:%M:%S} · 끝(메일 보냄) {now:%Y-%m-%d %H:%M:%S} · 걸린 시간 {m}분 {s}초 · 종료코드 {exit_code}"
    commits, head = new_commits()
    env_items = None
    try:
        import dbbackup, sysinfo
        env_items = sysinfo.collect(conf.get("REPORT_URL", ""), " — ".join(role.raw_role()), dbbackup.DEFAULT)
    except Exception as e: print(f"실행 환경 정보 생략: {e!r}")
    usage = None
    if not service:
        try:
            import cronreport
            usage = cronreport.usage_rows(os.environ.get("YT_RUN"))
        except Exception as e: print(f"AI 사용량 생략: {e!r}")
    net = None
    try:
        import cronreport
        net = cronreport.net_rows(os.environ.get("YT_RUN"))
    except Exception as e: print(f"네트워크 점검 결과 생략: {e!r}")
    page, counts = build(diff, titles(new) if new.exists() else {}, role.label(), status, meta, problems, commits, conf.get("REPORT_URL", ""), env_items, usage, net)
    page = redact(page, hide)
    summary = " · ".join(f"{k} {n}" for k, n in counts if n) or "새 내용 없음"
    subject = f"[yt-watcher-later][{role.label()}] {status} · {summary} ({now:%Y-%m-%d})"
    if dry:
        pathlib.Path(dry).write_text(page, encoding="utf-8")
        print(f"[dry] {dry} 저장 · 제목: {subject} · 첨부 {[n for n, _ in attachments(log, start, hide, tail)]}"); return False
    sent = deliver(conf, service, subject, page, attachments(log, start, hide, tail))
    if sent:
        LAST_HEAD.parent.mkdir(parents=True, exist_ok=True); LAST_HEAD.write_text(head + "\n", encoding="utf-8")
        again = resend_unsent(conf, service)
        if again: print(f"지난번에 못 보낸 메일 {again}통을 다시 보냈습니다")
    return sent


def safe_report(**kw):
    try: return report(**kw)
    except Exception as e:
        print(f"메일 발송 실패(실행 결과와는 무관): {e!r}"); return False


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--since"); p.add_argument("--log"); p.add_argument("--exit", type=int, default=0, dest="exit_code"); p.add_argument("--dry")
    safe_report(**vars(p.parse_args()))
