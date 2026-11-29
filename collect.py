"""yt-dlp로 info.json + 댓글 + 자막을 받고 정리한다. 429(요청 과다)에 대비해 간격/재시도/언어 순차 요청."""
import json, pathlib, subprocess, time
from cookiejar import cookie_copy
from vtt_to_text import vtt_to_text

class RateLimited(RuntimeError): pass

def _api_transcript(video_id, langs, log=None):
    """폴백: yt-dlp 가 자막을 못 받았을 때만 youtube-transcript-api 로 한 번 더 시도. 선호 언어가 없으면 있는 아무 언어(사람이 단 자막 우선).
    (언어, 텍스트) 또는 (None, None)."""
    try:
        from youtube_transcript_api import YouTubeTranscriptApi
        found = list(YouTubeTranscriptApi().list(video_id))
        if not found: return None, None
        rank = lambda x: (list(langs).index(x.language_code) if x.language_code in langs else len(langs), x.is_generated)
        t = min(found, key=rank).fetch()
        text = "\n".join(x.text.replace("\n", " ").strip() for x in t.snippets if x.text.strip())
        return (t.language_code, text) if text else (None, None)
    except Exception as e:
        if log is not None: log.append(f"[{video_id}] youtube-transcript-api 폴백 실패: {type(e).__name__}")
        return None, None

def _run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=900)
    return r, ("429" in r.stderr or "Too Many Requests" in r.stderr)

def _ytdlp(cfg, d, vid, extra, retries=3, log=None):
    base = ["yt-dlp", *(["--cookies", cookie_copy(cfg["cookies"])] if cfg.get("cookies") else []),
            "--skip-download", "--ignore-no-formats-error", "--ignore-errors",
            "--sleep-requests", "1", "--sleep-subtitles", "3",
            "-o", str(d / vid), *extra, f"https://www.youtube.com/watch?v={vid}"]
    for i in range(retries):
        r, limited = _run(base)
        if log is not None:
            log.extend(f"[{vid}] {l}" for l in r.stderr.splitlines() if l.startswith(("ERROR", "WARNING")))
            if limited: log.append(f"[{vid}] 429 -> {30 * 3 ** i}s 대기 후 재시도({i + 1}/{retries})")
        if not limited: return r
        time.sleep(30 * (3 ** i))                       # 30s, 90s, 270s
    raise RateLimited("HTTP 429 (재시도 후에도 요청 과다)")

def other_langs(info, langs):
    """선호 언어 자막이 없을 때 요청할 언어(최대 2개): 사람이 단 자막 → 자동 자막의 원어. 자동 '번역' 자막은 요청하지 않는다(429 가 잦다)."""
    manual = [k for k in (info.get("subtitles") or {}) if k != "live_chat"]
    auto = info.get("automatic_captions") or {}
    orig = [k for k in auto if k.endswith("-orig")] + ([info["language"]] if info.get("language") in auto else [])
    return [k for k in dict.fromkeys(manual + orig) if k not in langs][:2]

def collect(video_id, cfg, data_dir="data", log=None):
    d = pathlib.Path(data_dir) / video_id; d.mkdir(parents=True, exist_ok=True)
    info_p, tr_p = d / f"{video_id}.info.json", d / "transcript.txt"
    langs = cfg["langs"]
    vtt = lambda l: d / f"{video_id}.{l}.vtt"
    sub_429 = False                                      # 영상 정보는 받았는데 자막 요청이 YouTube 429 로 막힘
    first = not info_p.exists()
    if first:
        try:
            r = _ytdlp(cfg, d, video_id, ["--write-info-json", "--write-comments",
                       "--extractor-args", f"youtube:max_comments={cfg['max_comments']},all,0,0;comment_sort=top;lang=ko",
                       "--write-subs", "--write-auto-subs", "--sub-langs", langs[0], "--sub-format", "vtt"], log=log)
        except RateLimited:
            if not info_p.exists(): raise                # 영상 정보조차 못 받음 -> 실패
            sub_429 = True; r = None                     # 정보는 받음 -> 자막만 나중에 다시
        if r is not None and not info_p.exists():
            errs = [l for l in r.stderr.splitlines() if "ERROR" in l] or r.stderr.splitlines()[-3:]
            raise RuntimeError(f"yt-dlp 실패(code {r.returncode}): " + " | ".join(errs)[-400:])
    def have():                                          # 받아 둔 자막 언어: 선호 순, 그다음 나머지
        got = [p.name[len(video_id) + 1:-len(".vtt")] for p in sorted(d.glob(f"{video_id}.*.vtt"))]
        return sorted((g for g in got if g != "live_chat"), key=lambda g: langs.index(g) if g in langs else len(langs))
    def ask(l):
        nonlocal sub_429
        if sub_429 or have(): return                     # 하나라도 받았거나 이미 429 면 더 두드리지 않는다
        try: _ytdlp(cfg, d, video_id, ["--write-subs", "--write-auto-subs", "--sub-langs", l, "--sub-format", "vtt"], retries=2, log=log)
        except RateLimited: sub_429 = True
    # 첫 호출에서는 langs[0] 을 영상 정보와 함께 요청했다. 정보를 재사용하는 재시도에서는 첫 언어부터 다시 요청한다.
    for l in (langs[1:] if first else langs): ask(l)
    info = json.loads(info_p.read_text(encoding="utf-8"))
    for l in other_langs(info, langs): ask(l)            # 한국어·영어가 없으면 다른 언어라도 받는다(분석은 한국어로)
    lang = text = None
    for l in have():
        t = vtt_to_text(str(vtt(l)))
        if t.strip():
            lang, text = l, t; tr_p.write_text(text, encoding="utf-8"); break
    if not text and info.get("live_status") not in ("is_live", "is_upcoming"):   # 폴백 (진행 중인 라이브는 자막이 아직 없다)
        l, t = _api_transcript(video_id, langs, log)
        if t:
            lang, text, sub_429 = f"{l} (transcript-api)", t, False   # 출처 구분: DB transcript_lang 에 표시
            tr_p.write_text(text, encoding="utf-8")
            if log is not None: log.append(f"[{video_id}] yt-dlp 자막 실패 → youtube-transcript-api 로 받음")
    ud = info.get("upload_date") or ""
    return {
        "info": info, "transcript": text, "lang": lang, "sub_429": bool(sub_429 and not text),
        "meta": {
            "upload_date": f"{ud[:4]}-{ud[4:6]}-{ud[6:]}" if len(ud) == 8 else None,
            "channel": info.get("channel"), "channel_id": info.get("channel_id"),
            "channel_url": info.get("channel_url"), "uploader_id": info.get("uploader_id"),
            "duration_sec": info.get("duration"), "view_count": info.get("view_count"),
            "like_count": info.get("like_count"), "comment_count": info.get("comment_count"),
            "yt_categories": json.dumps(info.get("categories") or [], ensure_ascii=False),
            "yt_tags": json.dumps(info.get("tags") or [], ensure_ascii=False),
            "description": info.get("description"), "thumbnail": info.get("thumbnail"),
            "live_status": info.get("live_status"),
        },
    }
