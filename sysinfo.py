"""메일에 붙이는 '실행 환경' 정보: 컴퓨터 이름, IP, 작업 폴더, git, 실행 계정. 표준 라이브러리만 사용.

  uv run sysinfo.py            # 메일에 들어갈 내용을 그대로 출력

외부 서비스에 묻지 않는다. 공인 IP 는 리포트 주소(REPORT_URL)의 이름을 DNS 로 찾아 적는다.
어떤 항목을 못 얻어도 메일은 보내야 하므로 모든 항목은 실패하면 '확인 못함' 이 된다."""
import datetime, grp, os, pathlib, platform, pwd, re, socket, subprocess, sys, urllib.parse

ROOT = pathlib.Path(__file__).resolve().parent
UNKNOWN = "확인 못함"


def _run(*cmd):
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
        return p.stdout.strip() if p.returncode == 0 else ""
    except Exception: return ""


def _safe(f):
    try: return f() or UNKNOWN
    except Exception: return UNKNOWN


def clean_url(url):
    """주소에 든 계정·토큰(https://토큰@호스트/…)을 지운다."""
    return re.sub(r"^(\w+://)[^/@]*@", r"\1", url or "")


def addresses():
    """루프백을 뺀 모든 인터페이스의 주소. ['eth0 192.168.0.2/24', …]"""
    out = []
    for line in _run("ip", "-o", "addr", "show").splitlines():
        parts = line.split()
        if len(parts) > 3 and parts[1] != "lo" and parts[2] in ("inet", "inet6"): out.append(f"{parts[1]} {parts[3]}")
    return out or [f"(인터페이스 이름 모름) {a}" for a in _run("hostname", "-I").split()]


def resolved(url):
    host = urllib.parse.urlsplit(url or "").hostname
    if not host: return None
    ips = sorted({a[4][0] for a in socket.getaddrinfo(host, None)})
    return f"{host} → {', '.join(ips)}"


def git_info(folder):
    git = lambda *a: _run("git", "-C", str(folder), *a)
    if not git("rev-parse", "--git-dir"): return None
    changed = len(git("status", "--porcelain", "--untracked-files=no").splitlines())
    tags = git("tag", "--points-at", "HEAD").split()
    return [f"{folder}",
            f"브랜치 {git('rev-parse', '--abbrev-ref', 'HEAD')} · 커밋 {git('log', '-1', '--format=%h (%H)')}" + (f" · 태그 {', '.join(tags)}" if tags else ""),
            f"{git('log', '-1', '--format=%ad %an: %s', '--date=iso')}",
            f"원격 {clean_url(git('remote', 'get-url', 'origin')) or '없음'}",
            f"커밋하지 않은 수정 {changed}개"]


def account():
    u = pwd.getpwuid(os.getuid())
    groups = ", ".join(f"{g}({grp.getgrgid(g).gr_name})" for g in os.getgroups())
    return [f"{u.pw_name} · uid {os.getuid()} · gid {os.getgid()}({grp.getgrgid(os.getgid()).gr_name})", f"그룹 {groups}", f"홈 {u.pw_dir}"]


def collect(report_url="", role_text="", backup_dir=None):
    """[(항목, [줄, …])]"""
    items = [
        ("시스템", lambda: [f"{socket.gethostname()} (FQDN {socket.getfqdn()})", f"{platform.platform()}", f"Python {platform.python_version()}"]),
        ("역할", lambda: [role_text] if role_text else None),
        ("IP 주소", addresses),
        ("접속 주소의 IP", lambda: [r] if (r := resolved(report_url)) else None),
        ("작업 폴더(cwd)", lambda: [os.getcwd()] + ([] if os.getcwd() == str(ROOT) else [f"프로젝트 {ROOT}"])),
        ("git (소스)", lambda: git_info(ROOT)),
        ("git (DB 백업)", lambda: git_info(backup_dir) if backup_dir else None),
        ("실행 계정(id)", account),
        ("프로세스", lambda: [f"PID {os.getpid()} · 부모 {os.getppid()}", " ".join(sys.argv), f"{datetime.datetime.now().astimezone():%Y-%m-%d %H:%M:%S %Z (UTC%z)}"]),
    ]
    out = []
    for name, f in items:
        v = _safe(f)
        out.append((name, v if isinstance(v, list) else [v]))
    return out


if __name__ == "__main__":
    import dbbackup, role
    for name, lines in collect(role_text=" — ".join(role.raw_role()), backup_dir=dbbackup.DEFAULT):
        print(name); print(*(f"  {x}" for x in lines), sep="\n")
