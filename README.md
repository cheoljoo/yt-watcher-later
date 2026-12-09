# yt-watcher-later

YouTube 재생목록(예: `my-watch-later`)에 저장해 둔 영상을 매일 새벽 자동으로 수집해
스크립트(자막 원문)를 저장하고, Claude로 요약·분류·분석한 뒤 SQLite와 일별 HTML/JSON
리포트로 정리하는 도구입니다.

## 시세는 공용 DB(market-data-hub)를 거쳐 받는다

개발 서버에 `~/market-data-hub`(비공개 저장소)가 있으면 야후·FRED·한국은행 ECOS 는 그 코드가 받아 저장하고, 다른 프로젝트가 방금 받은 값은 다시 받지 않는다 (`hubdata.py`).

- 값은 지금처럼 `data/watchlater.db` 에 저장한다. 서비스 서버(psncs)는 백업한 DB 만으로 페이지를 만들므로 hub 가 필요 없다.
- hub 가 없거나(서비스 서버, 이 저장소를 받은 다른 사람) 받기에 실패하면 지금까지처럼 직접 받는다. `YT_NO_HUB=1` 이면 hub 를 쓰지 않는다.
- 하루 지표를 기록한 직후와 실행 끝(`work.py finish`)에 `watchlater.db` 의 지표 전부(값이 없는 지표의 정의 포함)·지표값·선행지표·연체율 장기 자료·연구용 시세를 hub 의 `yt-watcher-later` 자료로도 올린다(바뀐 것만, `hubdata.publish`). 화면과 계산은 `watchlater.db` 만 읽는다. 개발 서버는 양쪽에 저장하고, 서비스 서버(역할 service)는 hub 가 있어도 쓰지 않는다.
- 금투협·부동산원·KRX·SEC 합산·브라질 등 이 프로젝트만 쓰는 출처는 직접 받는다.
- hub 를 거친 야후 값의 날짜는 거래소 시간대 기준이다. 직접 받는 경로는 서머타임 구간의 환율·선물 날짜가 하루 어긋난다.

## 하는 일

1. `config.toml`의 `[[playlists]]`(소유자 owner별 여러 개)에 적힌 공개/일부공개 재생목록을 읽어 아직 처리하지 않은 영상을 찾는다 (쿠키 불필요).
2. 영상마다 `yt-dlp`로 메타데이터(info.json), 댓글, 자막을 받아 스크립트 텍스트로 정리한다.
3. 영상마다 `claude -p`(Claude 구독 계정, API 키 불필요)를 한 번 호출해 구조화된 분석을 받는다.
   - 카테고리(경제/AI/IT/…)와 2단계 태그, 추가 태그
   - 요약, 키워드, 등장 인물, 언급된 소스·git 링크, 댓글 중 의미 있는 내용
   - 경제 영상: 매크로 국면과 근거, 봐야 할 지표, 나중에 확인할 항목(확인 예정일 포함)
   - 모든 영상: 배울 점·나중에 확인할 것(event 포함)에서 숫자로 추적할 지표를 뽑아 지표에 없으면 자동 등록(설명·출처 매핑까지). 예전 영상은 실행마다 `track_backfill_per_run` 개씩 채움
   - 태그별 보기(`tags.html`): 카테고리 → 주제 → 추가 태그 계층, 태그 여러 개로 좁히기, 최신순(정렬 선택)·페이지당 개수 선택
   - New Business(`newbiz.html`): 사업 아이템 조사 글 목록·요약. 글 추가는 `newbiz_<slug>.py` 를 만들고 `newbiz.py` 의 `ARTICLES` 에 등록
   - 꼭 챙겨 볼 지표는 `config.toml` 의 `pinned_indicators` 에 묶음으로 적으면 지표 대시보드 맨 위에 나옴
4. 결과를 SQLite(`data/watchlater.db`)에 저장하고, 처리일별 HTML 리포트와 JSON을 만든다.
5. 생방송 출신이라 스크립트가 없던 영상은 7일 뒤 한 번만 다시 시도하고, 그래도 없으면 포기한다.

처리는 3단계다. (1) `fetcher.py`가 yt-dlp로 **병렬 수집**하며 429가 나면 병렬 수를 절반으로 줄이고 잠잠하면 다시 늘린다.
수집 로그는 `logs/collect-날짜.log`에 모은다. (2) 영상별로 Claude를 개별 호출해 분석한다(`parallel_analyze`개 병렬).
(3) 결과를 DB에 저장한다. 실패한 영상은 다음 실행에서 다시 시도하고, 구독 사용량 한도(429)가 나오면 남은 분석을 안전하게 미룬다.
각 영상에는 저장한 사람(`owner`)과 재생목록 이름이 기록되고 리포트에 표시된다.

## 두 가지 역할: 개발 및 AI 실행 서버 / 서비스 서버

빠른 **개발 및 AI 실행 서버**가 수집·AI 분석·DB 갱신을 모두 맡고, 느린 **서비스 서버(psncs)** 는 웹 서비스와 사용자 입력 받기만 한다. 둘은 **백업 저장소(git)** 와 **inbox 파일**로만 이어진다.
같은 코드를 두 곳에 두고, 실행하는 컴퓨터가 어느 역할인지는 코드가 스스로 판단한다(`role.py`).

| | 개발 및 AI 실행 서버 (`dev`) | 서비스 서버 (`service`, psncs) |
|---|---|---|
| 하는 일 | 수집·AI 분석·확인 판정·리포트 생성, **DB 원본** | 웹 서비스(nginx + `opinion_server.py`), 사용자 입력 받기 |
| 매일 | cron 01:00 `run_skill.sh --agy` | cron 10분마다 `service_sync.py` (백업 pull → 복원) |
| DB | 원본. 서비스 서버 입력(inbox)을 맨 처음 반영한 뒤 AI 작업 | 백업에서 **다시 만든 사본**(복원하면 덮어쓰지만, 개발 및 AI 실행 서버가 아직 안 가져간 inbox 입력은 복원 직후 다시 반영) |
| 백업 | 끝날 때 덤프 → `BACKUP_TIME` 기록 → commit·push | **pull 만** 한다(읽기 전용 사본). `BACKUP_TIME` 2행(만든 컴퓨터)이 **자기 자신이면 복원하지 않는다** — 자기 DB 가 더 새것이라서 |
| 갱신 전 DB 사본 | 일일 실행 시작 때 `data/watchlater.db.bak` 한 개(덮어씀) | 새 백업이 확인돼 **교체하기 직전에만** `data/watchlater.db.bak` 한 개(덮어씀) |
| 입력(의견·액션·별표) | 서비스 서버 inbox 를 가져와 DB 에 반영하고 ack | 저장하면 DB 와 **inbox 에 한 줄씩 쌓는다** |

**역할 판단** (`uv run role.py --why`, `make role`): 환경변수 `YT_ROLE` → 파일 `~/.config/yt-watcher-later/role` → `config.toml` 의 `service_hostnames` 에 이 컴퓨터 이름이 있으면 `service`, 없으면 `dev`.
`config.toml` 의 `split_from`(분리 시작 시각) **전에는** 서비스 서버도 예전처럼 전부 한다(`legacy`). 개발 및 AI 실행 서버는 그 시각 전에는 실행하지 않는다. 현재 `split_from = "2026-11-27 06:00"` — 11/27 01:00 새벽 실행까지는 psncs 가 기존과 똑같이 돈다.

### 구조도

```mermaid
flowchart LR
    U["👤 사용자 브라우저"]

    subgraph SVC["🌐 서비스 서버 (psncs) — 웹 + 입력 받기"]
        direction TB
        NG["nginx<br/>reports/*.html 정적 서비스"]
        API["opinion_server.py<br/>/save /action /opinion_action /star 등 (토큰)"]
        SDB[("DB 사본<br/>data/watchlater.db")]
        IN[/"inbox<br/>data/inbox/*.jsonl<br/>(사용자 입력을 한 줄씩 쌓음)"/]
        SYNC["service_sync.py<br/>cron 10분마다"]
        NG --- API
        API -->|"저장 즉시 반영"| SDB
        API -->|"성공한 입력 append"| IN
        SYNC -->|"BACKUP_TIME 이 달라지면<br/>DB 복원 + 리포트 재생성(네트워크 없음)"| SDB
        SYNC --> NG
    end

    subgraph GH["📦 백업 저장소 (GitHub, 비공개)"]
        BK["schema.sql + 표별 *.jsonl<br/>BACKUP_TIME(백업이 끝난 시각)<br/>README · HISTORY"]
    end

    subgraph DEV["⚙️ 개발 및 AI 실행 서버 — AI 작업 + DB 원본"]
        direction TB
        CRON["cron 01:00<br/>run_skill.sh --agy"]
        APPLY["inbox_apply.py<br/>ssh 닫기 → scp 가져오기<br/>→ DB 반영 → ssh 삭제"]
        DDB[("DB 원본<br/>data/watchlater.db")]
        AI["수집 · AI 분석(agy/claude)<br/>확인 판정 · 주별 큰 일 · 부자들"]
        RPT["리포트 HTML/JSON 생성"]
        DUMP["dbbackup.py sync<br/>덤프 → BACKUP_TIME → commit·push"]
        CRON --> APPLY --> DDB
        DDB --> AI --> DDB
        DDB --> RPT
        DDB --> DUMP
    end

    U <-->|"페이지 보기 · 💬 ⭐ 🎯 입력"| NG
    U -->|"입력 POST"| API
    APPLY <-->|"ssh / scp (.env 의 PSNCS_*)"| IN
    DUMP -->|"git push"| BK
    SYNC <-->|"git fetch · reset --hard"| BK
```

### 하루의 진행 순서

```mermaid
flowchart TD
    A["👤 낮: 사용자가 서비스 서버에서<br/>의견 저장 · 액션 · 별표 클릭"] --> B["서비스 서버: DB 에 즉시 반영(화면에 바로 보임)<br/>+ inbox/current.jsonl 에 이벤트 한 줄 append"]
    B --> C{"개발 및 AI 실행 서버 cron 01:00 시작"}
    C --> D["① inbox_apply.py: ssh 로 서비스 서버에서 <code>inbox.py close</code><br/>쌓던 파일을 닫고(이름 변경) 닫힌 파일 목록을 받음<br/>※ 이후 도착하는 입력은 새 current 에 쌓임"]
    D --> D2["② scp 로 닫힌 파일을 개발 및 AI 실행 서버로 가져옴"]
    D2 --> E["③ 이벤트 id 로 중복을 걸러 시각순으로 개발 DB 에 반영(표시일·처리완료일은 누른 시각)<br/>(AI 의견이 이미 달린 항목 수정 등은 거부, 사유 기록: 표 inbox_applied)"]
    E --> F["④ DB commit 뒤에만 ssh 로 <code>inbox.py ack</code> —<br/>반영한 닫힌 파일만 서비스 서버에서 삭제"]
    F --> G["⑤ 수집 → AI 분석 → 지표 시세 → 확인 판정 → 의견 답 → 리포트 생성"]
    G --> H["⑥ dbbackup.py sync<br/>덤프 → README·HISTORY·<b>BACKUP_TIME</b> 갱신 → commit → git gc → push"]
    H --> I["서비스 서버 cron (10분마다): git fetch + reset --hard"]
    I --> J{"BACKUP_TIME 이<br/>지난번 복원한 것과 다른가?"}
    J -- "같음 (또는 자기가 만든 백업)" --> K["아무것도 안 함 (기존 DB 로 계속 서비스)"]
    J -- "다름" --> P["⑦ 프로젝트 소스 git pull --ff-only<br/>(바뀌었으면 새 코드로 다시 실행)"]
    P --> L["⑧ 새 파일(watchlater.db.new)로 복원 → 행 수 검증<br/>→ 기존 DB 를 watchlater.db.bak 으로 복사 → os.replace 로 교체"]
    L --> M["⑨ 남은 inbox 입력 다시 반영 → 리포트 다시 만들기 (YT_NO_FETCH=1: 시세·AI 없이 DB 값만)"]
    M --> R{"소스의 .py 나 의존성이<br/>바뀌었나?"}
    R -- "예" --> S["⑩ 입력 서버(yt-opinion) 재시작"]
    R -- "아니오" --> N
    S --> N["서비스 서버가 AI 의견·새 판정이 들어간 DB 로 서비스"]
    N --> A
```

**문제가 생기면 어디를 볼까**
- `make backup-status` — 백업 저장소의 마지막 백업 시각(`BACKUP_TIME`)과 서비스 서버가 마지막으로 복원한 시각. 둘이 다르면 아직 복원 전, 백업 시각이 오래됐으면 개발 및 AI 실행 서버 쪽에서 멈춘 것이다.
- `make inbox-status`(서비스 서버) — 개발 및 AI 실행 서버가 아직 안 가져간 입력 수. 계속 쌓이면 개발 및 AI 실행 서버가 안 도는 것.
- 개발 및 AI 실행 서버 `logs/daily.log`(inbox 반영 줄·백업 push 줄), 서비스 서버 `logs/service.log`.
- 백업 저장소 `HISTORY.md` — 백업마다 한 줄(시각·행 수·바뀐 표).

### 처음 설정과 자주 쓰는 명령
| 대상 | 명령 |
|---|---|
| 개발 및 AI 실행 서버 처음 한 번 | `make dev-init` (백업 저장소 clone + DB 복원) → 프로젝트 폴더에 **`.env`**(필수) 를 만들고 `PSNCS_HOST`·`PSNCS_ID`·`PSNCS_YT_WATCH_DIR`(필수; 선택 `PSNCS_PORT`·`PSNCS_PASSWD`·`PSNCS_SSH_OPTS`) 기재 → `make inbox-dry`(ssh 연결 확인) → `make cron-dev`. **`.env` 가 없거나 `PSNCS_*` 필수 값이 없으면 `inbox_apply.py` 가 오류(종료코드 2)를 내고 `run_skill.sh` 가 개발 및 AI 실행 서버 실행을 멈춘다.** 접속은 ssh 키(권장) 또는 `PSNCS_PASSWD`(`sshpass` 필요: `sudo apt install sshpass`)로 한다 |
| 서비스 서버 처음 한 번 | `make cron-service` (10분마다 `service_sync.py`; 분리가 끝나면 예전 01:00 `run_skill.sh` 줄은 지운다) → `make opinion-restart`(입력 서버가 inbox 를 쌓도록 코드 반영) |
| 상태 확인 | `make role` · `make backup-status` · `make inbox-status` |
| 수동 실행 | 개발: `make daily` · `make inbox-apply` / 서비스: `make service-sync` · `make service-force` |

### 개발 및 AI 실행 서버 `.env` 예
```
PSNCS_HOST='psncs.iptime.org'
PSNCS_ID='cheoljoo'
PSNCS_YT_WATCH_DIR='~/code/yt-watcher-later'   # 서비스 서버의 프로젝트 폴더(inbox 는 그 아래 data/inbox)
PSNCS_PORT=22443
# PSNCS_PASSWD='...'          # 비밀번호 접속일 때만(sshpass 필요). 가능하면 ssh 키를 등록하고 이 줄은 쓰지 않는다
# PSNCS_SSH_OPTS=-i ~/.ssh/id_ed25519
```
컴퓨터마다 다른 실행 설정(예: `agy` 에만 프록시 적용)은 `~/.config/yt-watcher-later/run.env` 에 셸 문법으로 적는다(있으면 `run_skill.sh` 가 읽는다). cron 은 `~/.bashrc` 를 읽지 않는다.

`.env` 는 git 에 올라가지 않는다(.gitignore). 이름은 `ssh`/`scp` 가 접속하는 곳일 뿐이라, 서비스 서버 쪽에는 이 값이 필요 없다.

### 내일(11/27) 새벽 이후 단계별 확인 순서
1. **(01:00 이후) psncs**: 평소처럼 돈 기록 확인 — `tail logs/daily.log`("DB 백업 … push 완료"), `make backup-status`(백업 시각이 오늘 새벽).
2. **psncs**: `make role` → 06:00 이후면 `service`. `make cron-service`(10분마다 복원 확인) 와 `make opinion-restart`(입력 서버가 새 코드로 inbox 를 쌓도록) 실행. 이후 브라우저에서 의견·별표를 하나 눌러 보고 `make inbox-status` 가 1건 이상인지 확인.
3. **개발 및 AI 실행 서버**: `make dev-init`(백업 clone + DB 복원) → `.env` 작성 → `make role`(`dev`) → `make inbox-dry`(ssh 로 쌓인 입력 개수가 보이는지).
4. **개발 및 AI 실행 서버**: `make inbox-apply`(2번에서 누른 입력이 반영되고 psncs 의 파일이 지워지는지) → `make daily`(전체 한 번 돌려 백업 push 까지) → 로그에서 inbox 줄과 push 줄 확인.
5. **psncs**: 10분 안에(또는 `make service-sync`) 새 백업 시각을 보고 복원했는지 — `make backup-status` 에서 두 시각이 같아지고 `logs/service.log` 에 "복원 완료".
6. **개발 및 AI 실행 서버**: `make cron-dev` 로 매일 01:00 등록. (psncs 는 2026-11-27 에 예전 01:00 `run_skill.sh` 줄을 지우고 10분 `service_sync.py` 줄만 남겼다.)

서비스 서버는 새 백업이 있을 때 소스도 함께 `git pull` 하고, `.py`·`pyproject.toml`·`uv.lock` 이 바뀌었으면 입력 서버를 스스로 재시작한다(문서·Makefile 만 바뀌면 재시작하지 않음). 생성·재시작이 실패하면 다음 10분 회차에 다시 한다. 백업이 그대로면 소스도 받지 않는다.

**손으로 `git pull` 했거나 입력 서버 코드를 직접 고친 뒤에는 `make opinion-restart`** — 떠 있는 서버는 옛 코드로 계속 돌아 inbox 를 쌓지 않을 수 있다.

주의: 서비스 서버의 백업 폴더(`~/yt-watcher-later-backup`)는 `service_sync.py` 가 원격과 똑같이 맞추는(reset --hard) 읽기 전용 사본이다. 거기서 직접 commit·push 하지 않는다.

## 구성

| 파일 | 역할 |
|---|---|
| `main.py` | 전체 흐름 (재생목록 → 수집 → 분석 → 저장 → 리포트) |
| `fetch_list.py` | 재생목록 조회 |
| `fetcher.py` | 병렬·적응형 수집 + 로그 모음 |
| `collect.py` | yt-dlp로 info.json·댓글·자막 수집 (429 재시도 포함) |
| `vtt_to_text.py` | VTT 자막 → 중복 제거한 텍스트 |
| `analyze.py` | `claude -p --json-schema`로 구조화 분석 |
| `db.py` | SQLite 스키마 (videos, people, links, tags, checks) |
| `report.py` | 일별 HTML 리포트 (카테고리 → 주제 → 업로드일 순) |
| `stats.py` | 시청 성향 분석 페이지(`stats.html`): 많이 보는 채널·자주 나오는 인물 (DB만 사용, 리포트 생성 끝에 실행) |
| `highlight.py` | 인상 깊은 영상 모음(`highlights.html`): 영상 카드의 ☆ 버튼으로 별표(`stars` 표)를 단 영상이 보인다. `/yt-highlight URL` 스킬이 상세 분석을 만들어 `submit` 하면 자동으로 별표가 달린다 (별표만 단 영상은 일일 리포트 요약 카드로 보임) |
| `todo.py` / `todo_data.py` | **TODO 페이지**(`todo.html`): 나중에 만들 것. 항목 내용은 `todo_data.ITEMS`(적은 날·고친 날·적은 기록·작성 AI). 항목마다 🎯 직접 해보기(액션 페이지의 메모·Action Done·보고서 요청)·나의 의견(AI 의견)·의견 action 을 쓸 수 있고 `todo:<key>` 로 저장된다 |
| `delinq.py` / `delinq_fetch.py` / `delinq_data.py` | 지표 연결 사례 **연체율 상승 시 대책**(`linkage_delinquency.html`, 연체이자 규정·대출금리, 주가와의 선후 비교, 앞서는 신호 시험, 위험 산업 포함. 장별 그래프는 `delinq_sections.py`·`delinq_charts.py`, 뉴욕 연준 xlsx 는 직접 받는다). 장기 시계열(미국 FRED, 한국 ECOS, 주가)은 `delinq_series` 표에 두고 매일 한 번 새로 받는다. hub 를 먼저 쓰고 hub 보다 오래된 구간만 직접 받으며, 전체를 hub 의 `yt-watcher-later` 자료(`delinq:<이름>`)로도 저장한다 |
| `chartlegend.py` | 선 그래프 공통 범례: 범례나 선을 누르면 그 선이 굵어지고 앞으로 나오며 나머지는 흐려진다(여러 개 선택 가능). 지표 연결·연체율 사례·선행지수·서대리TV·New Business·액션 보고서의 선 그래프에 적용 |
| `daynews.py` | 전날(한국 시간)의 **가장 큰 경제 사건** 한국 1개·해외 1개(`day_events` 표). 새벽 실행의 `daynews` 단계가 웹 검색으로 찾고, 날짜별 리포트 맨 위·홈의 처리 목록(그날 행 아래)·결과 메일에 보이고, `daynews.html` 에 모아서 지역·분류·기간·작성 AI 로 골라 본다. 홈의 처리 목록에는 최근 5개 리포트만 있고, 전체 목록은 이 페이지 아래에 있다. 실행을 걸러 빈 날은 최근 7일 안에서 다음에 채운다 |
| `checkstar.py` | 확인 항목의 중요 별표(`check_stars` 표). 홈·날짜별 리포트·앞으로 확인할 것·확인한 것 페이지(영상 카드를 같이 쓰는 날짜·주제별 보기 포함)의 항목마다 ☆ 중요 버튼이 있고, 누른 항목은 ★ 표시와 노란 배경으로 보인다. 앞으로 확인할 것·확인한 것 페이지에는 '⭐ 별표' 선택 칸(모두·별표·별표 없는 것)이 있다. 날짜별 리포트의 '확인한 항목'은 접혀 있고 제목에 별표 수가 나온다. 별표한 확인 대기 항목은 영상을 다시 분석해도 지우지 않는다 |
| `opinions.py` / `opinion_server.py` | 영상 카드의 '나의 의견' 칸 → 저장 서버(127.0.0.1:8650, nginx `/yt_watch_later/api/`, 토큰 `~/.config/yt-watcher-later/token`, systemd 사용자 서비스 `yt-opinion`) → `opinions`·`actions`·`opinion_actions`·`stars` 표(💬 의견·🎯 직접 해보기·💬 의견 action·⭐ 인상 깊은 영상 버튼). `actions.html`(`actions.py`)은 동영상/나의 의견 액션을 주제·종류·처리완료(Action Done)·페이지당 개수로 골라 본다. cron 이 AI 의견을 채우고 `opinions.html`(나와 AI 의견)을 만든다 |
| `comments.py` | 별도 페이지(New Business 글·지표 연결 사례·선행지수·투자 방식) 아래의 댓글 칸. 작성자 이름을 적고 여러 개 남기며, **AI 응답 요청**을 누른 댓글만 cron(`work.py` 의 `comment` 단계)이 웹을 검색해 답한다(나의 의견에 대한 AI 의견도 같은 방식). `page_comments` 표(백업에 포함), 저장은 `opinion_server.py`(`/comment`, `/comment_ai`, `GET /comments/<페이지>`) → inbox → 개발 서버 DB. 새 글 페이지는 `report.write_article()` 로 쓰면 댓글 칸이 자동으로 붙는다(`CLAUDE.md`) |
| `action_report.py` | 액션 페이지에서 느낀 점·추가 질문을 쓰고 **저장한 뒤** 누르는 **별도 페이지 생성(LLM)** 요청을 cron(`run_skill.sh`)이 처리: 나의 의견·AI 의견·직접 해보고 느낀 점·추적 지표를 입력으로 **claude** 가 웹을 조사해 상세 보고서를 쓴다. claude 는 프로젝트의 읽기 전용 복사본(git 의 소스·문서 + reports/ 페이지, `.env`·`data/` 제외)에서 실행되어 소스를 확인하고 프로젝트 페이지 링크를 넣을 수 있다(수정은 못 함). 본문·경로는 `action_reports` 표, HTML 은 `action_reports/`(cron 이 git 에 commit·push, **공개**)·`reports/action_reports/`(DB 로 다시 만듦). 영상 카드·액션 페이지·홈에 링크하고, 그 영상의 켜진 액션은 Action Done(처리완료)으로 둔다. 추이 그래프·상관계수·backtest(5년 이상)는 claude 가 설계만 하고 `action_analysis.py` 가 계산한다. 만들어진 보고서만 모은 목록은 `action_report_list.html`. 보고서는 처음에 `preview` 이고 목록(preview 일 때만)이나 보고서 맨 아래(언제나)에서 `selected`·`drop` 중 하나를 고른다(마지막에 고른 값, inbox 로 전달). 보고서 아래에는 글 페이지와 같은 댓글 칸(AI 응답 요청)이 있다 |
| `export_json.py` | DB → 사람이 읽기 좋은 JSON |
| `autocheck.py` | 확인일이 지난 항목의 자동 판정. 확인일이 오래된 것부터 **한 번 실행에 20개**(`config.toml` 의 `checks_per_run`)까지만 하고 남은 것은 다음 실행에서 이어서 한다(같은 날 두 번 실행하면 40개). 홈에는 차례를 기다리는 항목이 접혀 보인다 |
| `check.py` | 확인 항목 결과 기록, 시청일 기록 |
| `run_daily.sh` | cron 진입점 — 항목마다 `claude -p` 를 호출하는 방식 (중복 실행 방지) |
| `run_skill.sh` | cron 진입점 — **스킬 모드**: 수집(코드) → Claude 세션 1개가 `yt-daily` 스킬로 모든 작업 처리 → 리포트(코드) |
| `work.py` | 스킬 모드 작업 관리자 (`collect`/`start`/`next`/`submit`/`skip`/`status`/`finish`) |
| `.claude/skills/yt-daily/` | 스킬 정의. `work.py next` 로 작업을 받아 JSON 을 만들어 제출하는 반복 절차 |
| `config.toml` | 재생목록 URL, 언어, 모델 등 설정 |

### 웹 입력 로그인 (auth.py)
- 입력(의견·액션·별표·형광펜·댓글 등)은 **이메일 + 비밀번호 로그인**이 있어야 저장된다. 계정이 없으면 로그인 창의 '계정 만들기'로 만든다. 한 번 로그인하면 쿠키 `ytwl_session`(만료 없음, 요청마다 수명 연장)으로 계속 쓴다. 화면 왼쪽 아래의 작은 칩으로 로그인·로그아웃.
- 예전 공유 토큰(`X-Token`)은 꺼져 있다(`YTWL_LEGACY_TOKEN=1` 일 때만 다시 켜짐). 서비스 서버 재시작 필요(`systemctl --user restart yt-opinion`).
- DB 표: `accounts`(가입 때 IP·브라우저·언어·시간대·화면 등), `sessions`(쿠키 sha256), `login_log`(가입·비밀번호 로그인·**쿠키 로그인**·실패·로그아웃을 모두 쌓음), `input_log`(어느 계정이 어떤 입력을 했는가), `page_comments.author_id`, `text_markers.account_id`.
- **Google 로그인**: `~/.config/yt-watcher-later/env`(또는 `.env`)에 `GOOGLE_CLIENT_ID=<OAuth 웹 클라이언트 ID>` 를 적으면 로그인 창에 Google 버튼이 나온다(없으면 숨김). 서버가 Google tokeninfo 로 ID 토큰을 확인(서비스 서버가 인터넷에 나갈 수 있어야 함)하고 그 이메일로 로그인·가입시킨다(`accounts.provider='google'`). **Google 은 http 주소를 승인된 JavaScript 원본으로 받지 않으므로 사이트가 https 여야 한다.** 로그인하지 않은 첫 방문에는 로그인 창이 자동으로 뜬다(닫으면 그 탭에서는 다시 안 뜸).
- 서비스 서버의 가입·로그인·입력 기록은 inbox 이벤트(`signup`·`login`, 입력 이벤트의 `user`·`meta`)로 개발 서버 DB 에 반영된다. 비밀번호 해시(scrypt)가 DB 백업에 들어가므로 백업 저장소는 비공개로 둔다.


## 요구 사항

- Linux, [uv](https://docs.astral.sh/uv/), Python 3.13
- `yt-dlp` (uv tool 등으로 설치)
- Claude Code CLI(`claude`)에 구독 계정으로 로그인되어 있을 것
- 대상 재생목록은 **공개 또는 일부 공개**여야 한다. ("나중에 볼 동영상(WL)"은 로그인 쿠키가
  필요하고 세션이 자주 무효화되어 자동화에 맞지 않는다.)

## 사용법

```bash
# config.toml 의 playlist_url 을 본인 재생목록으로 수정한 뒤
uv run main.py                 # 새 영상 전부 처리
uv run main.py --limit 3       # 최대 3개만
uv run main.py --only VIDEO_ID # 특정 영상만 (이미 처리했어도 다시)
uv run main.py --show-top 20   # 재생목록 상위 20개 보기

uv run export_json.py          # reports/watchlater.json (스크립트 원문 제외)
uv run export_json.py --full   # data/watchlater_full.json (원문 포함)

uv run check.py list --due     # 확인할 시점이 된 항목
uv run check.py set ID --status confirmed --result "..." --opinion "..." --reason "..."
uv run check.py watched VIDEO_ID [YYYY-MM-DD]
```

스킬 모드(권장 실험): 스킬 안에서는 `claude -p` 를 다시 호출하지 않는다. cron 이 `claude -p /yt-daily` 를 **한 번**
실행하면, 그 세션이 `work.py next`로 DB의 대기 작업(영상 분석·지표 설명·출처 매핑·의미 해설·매크로 위치·확인 판정)을
차례로 받아 `submit` 한다. 수집은 새 영상을 전부 하지만, **Claude 영상 분석은 한 번 실행에 최대 `max_analyze`(config.toml, 기본 30)개**이고 나머지는 다음 날로 넘어간다(재생목록 앞쪽부터). 아직 분석되지 않은 영상 수는 `reports/index.html`(과 오늘 리포트)에 표시된다. 입력이 세션 한도(`BUDGET`, 기본 70만자)를 넘으면 다음 라운드(`ROUNDS`, 기본 4)에서 이어간다.

매일 자동 실행 예 (crontab):

```
0 1 * * * /path/to/yt-watcher-later/run_daily.sh >> /path/to/yt-watcher-later/logs/daily.log 2>&1
```

`run_daily.sh`의 `cd` 경로와 `PATH`는 환경에 맞게 고쳐서 쓴다.

## 산출물

- `data/<영상ID>/` — `transcript.txt`, 자막 원본(`.vtt`), `info.json`, `analysis.json`, `summary.md`
- `data/watchlater.db` — SQLite (스크립트 원문 포함)
- `reports/YYYY-MM-DD.html`, `reports/index.html`, `reports/watchlater.json`

이 산출물에는 개인 시청 기록이 담기므로 저장소에는 올리지 않는다 (`.gitignore`).
리포트를 웹으로 공개할 때는 `reports/` 폴더만 노출하고, 접근 제한 여부를 스스로 판단할 것.

## 주의

- YouTube가 요청이 많으면 `HTTP 429`를 돌려준다. 한글 자막을 먼저 받고 없을 때만 영어를
  요청하며, 요청 간 대기와 재시도를 둔다.
- 요약·분류·전망은 모델의 해석이며 자막은 자동 음성인식이라 오인식이 있을 수 있다.
  투자 판단의 근거로 쓰기 전에 원문과 대조할 것.

## 라이선스

Apache License 2.0 — [LICENSE](LICENSE) 참고.

## DB 백업/복구
`uv run dbbackup.py dump` 는 DB 를 `~/yt-watcher-later-backup`(또는 `$YT_BACKUP_DIR`)에 `schema.sql` + 표별 `<표>.jsonl`(행당 한 줄, 기본키 순)로 저장한다. 바뀐 행만 git diff 에 나타난다. 폴더가 있으면 `work.py finish` 가 덤프하고, `run_skill.sh` 끝에서 `dbbackup.py sync` 가 README.md·HISTORY.md(백업 시각·변경 내역) 갱신 + 백업 저장소 commit·push 까지 자동으로 한다(`make backup-push` 로 수동 실행). 복구: `uv run dbbackup.py restore 백업폴더 새DB경로`, 비교: `verify`. 개인 의견·자막이 들어 있으므로 공개 저장소가 아닌 별도 비공개 저장소에 둘 것.

- **이 방식을 선택한 이유**:
  - **Git LFS 대신 일반 Git 텍스트 증분 사용**: GitHub 무료 계정의 Git LFS는 스토리지 10GiB / 월 대역폭 10GiB 제한이 있고, 바이너리는 커밋마다 파일 전체가 새로 누적된다(예: 350MB DB를 매일 커밋하면 한 달에 10GiB를 초과). 반면 일반 Git은 텍스트의 바뀐 줄(diff)만 압축 저장하므로 DB 전체 크기가 커져도 매일 추가되는 증분만큼만 쌓여 무료 한도 안에서 장기간 유지할 수 있다.
  - **단일 파일 100MB 제한 대응**: GitHub은 단일 파일 50MB 초과 시 경고, 100MB 초과 시 push를 차단한다. 이를 피하기 위해 `dbbackup.py`는 표 하나가 40MB를 넘으면 약 25MB 단위의 여러 조각(`<표>.s00.jsonl`, `.s01.jsonl` …)으로 자동 분할하며, 기본키 해시로 조각을 배정해 행이 늘어나도 기존 행이 제자리에 유지되도록 설계했다.
- **향후 `.git` 크기가 문제가 될 때의 대안 (GitHub Releases)**:
  - 장기 운영으로 `.git` 히스토리 자체가 커져 부담이 되면, 비공개 백업 저장소의 **GitHub Releases**에 `latest` 태그만 유지하면서 SQLite 스냅샷(`sqlite3 ... ".backup ..."` 후 압축)을 `gh release upload latest <파일> --clobber`로 덮어쓰는 방식으로 전환하면 된다(파일당 최대 2GB, LFS 한도 미사용, 히스토리 미누적).

## 자막(스크립트) 수집과 재시도
- 언어: 한국어 → 영어 → 그 밖의 언어(사람이 단 자막, 없으면 자동 자막의 원어). 어떤 언어든 분석 결과는 한국어로 쓴다.
- 자막을 받지 못한 영상(`pending_retry`, 생방송 여부 무관): **7일 뒤 한 번만** 다시 확인하고, 그래도 없으면 `gave_up` 으로 두고 중단한다(그 확인이 429·수집 실패로 끝나 확인 자체를 못 했으면 다음 날 다시, 총 5회까지). 그 뒤에는 `./run_skill.sh --retry-failed` 로 직접 다시 시도할 수 있다.
- 자막이 없는 영상은 DB 에 남기고(지우면 재생목록에 있어 다시 분석된다) 제목 앞에 NO SCRIPT 배지를 붙인다.

## 자막을 못 받을 때 (YouTube 429)
- 영상 정보(제목·설명·댓글)는 받았는데 자막 요청만 429 로 막히면 영상을 실패 처리하지 않는다. 제목·설명·댓글만으로 분석하고 `transcript_status='meta_only'` 로 표시한다(카드에 📝 '자막을 받지 못해 … 내용 정확도가 낮습니다').
- 다음 날부터 자막만 다시 받아 보고(최대 5회), 받으면 그 영상을 다시 분석해 `ok` 로 바꾼다. 5회 실패하면 `gave_up`.
- 자막 429 도 병렬 수 조절 신호로 쓴다. agy 로 영상 내용을 기술시켜 자막 대신 쓰는 방식은 시험 결과 영상 본문을 읽지 못해 채택하지 않았다.
- **폴백**: yt-dlp 가 자막을 못 받으면(429 포함, 진행 중 라이브 제외) `youtube-transcript-api` 로 한 번 더 시도한다. 받으면 `transcript_lang` 이 `ko (transcript-api)` 처럼 출처가 구분되어 저장되고, 그래도 실패하면 위의 meta_only(설명·댓글 기반) 경로로 이어진다.

## cron 점검과 AI 사용량 (cronreport.py, 스킬 yt-cron-check)
- Claude Code(이 프로젝트 안)에서 "cron 에서 yt 잘 동작했는지 확인해주세요" 또는 `/yt-cron-check` → 실행 결과, Claude·agy 토큰 수와 합계, 그 실행이 쓴 5시간·7일 사용률(%)을 표로 보여 준다.
- `run_skill.sh` 가 AI 호출 전후에 `claude -p /usage`·`agy -p /usage` 값을, 세션·액션 보고서마다 토큰을 `logs/usage.jsonl` 에 기록한다. %는 끝 − 시작이라 같은 계정의 다른 사용이 섞이며, 기록 전의 실행은 %를 알 수 없다.
- 직접 보기: `uv run cronreport.py report --psncs`

## 지표 자료원과 AI 출처 주소
- 브라질: 기준금리·IPCA 는 브라질 중앙은행 SGS(`bcb`), 10년물 금리는 재무부 Tesouro Direto(`tesouro`), 헤알 환율은 Yahoo. 재무부 사이트는 사내망에서 직접 접속이 막혀 프록시가 있는 환경에서만 받아진다.
- agy 의 웹 검색이 주는 Google 중계 주소는 `linkfix.py` 가 저장할 때 원문 주소로 바꾼다(못 바꾸면 그대로 두고 `work.py finish` 때 다시 시도).


## 네트워크 점검과 장애 대비
- **시작 전 점검(`netcheck.py wait`)**: `run_skill.sh` 가 시작할 때 YouTube·FRED·Yahoo·ECOS·뉴욕 연준·GitHub·AI(claude·agy)·메일 서버에 닿는지 본다. 쓰는 AI 에 닿지 않으면 `netcheck_tries`(4)번, `netcheck_wait_sec`(120초) 간격으로 기다렸다 다시 보고, 끝까지 안 되면 **작업을 하지 않고 종료코드 3 으로 끝낸다**(결과 메일은 '실패'로 나간다, 다음 실행에서 이어서 처리). 나머지 곳이 안 되는 것은 알리기만 한다.
- **못 받은 것 기록(`netfail.py`)**: 시세·금투협·뉴욕 연준·영상 수집·hub·메일에서 실패하면 `data/_net/fail-날짜.jsonl` 에 호스트·종류(DNS·시간 초과·연결 거부·TLS·HTTP 번호)와 함께 남기고, 실행 끝에 `netcheck.py summary` 가 "네트워크 실패 N건 — 호스트별"을 실행 로그에 적는다(N 이 있으면 결과 메일이 '확인 필요').
- **재시도**: 지표 값은 이번 실행에서 처음 받을 때 오늘 값이 일부만 있으면 최근 10일 안에 값이 있던 지표 중 빠진 것만 다시 받는다. 선행지수·연체율 장기 시계열은 오늘 못 받은 계열만 다시 받는다.
- **메일**: 보내기에 실패하면 10초·30초 뒤 다시 하고(회사 서버와 Gmail 각각), 둘 다 안 되면 `data/_mail/unsent/` 에 저장했다가 다음 메일을 보낼 때 "[재발송]"으로 다시 보낸다. 결과 메일에는 점검 결과 칸이 붙는다.
- **연습**: `NETCHECK_FAKE_DOWN=agy NETCHECK_TRIES=2 NETCHECK_WAIT=1 YT_NO_MAIL=1 ./run_skill.sh --agy --no-collect --no-finish` — agy 가 안 되는 것처럼 보고 작업 전에 멈추는지 본다(DB 는 건드리지 않음). `uv run netcheck.py` 는 한 번 점검만 한다.

## 실행 결과 메일 (mailreport.py)

실행이 끝나면 바뀐 내용(새 영상·분석·받은 입력·의견·확인 판정·표별 변화·새 커밋)을 HTML 메일(라이트/다크)로 보내고 로그를 첨부한다.
개발 서버 메일의 위쪽에는 **AI 사용량** 칸이 붙는다: claude·agy 의 토큰(입력+출력, 입력/출력, 캐시 읽기, 세션·호출 수), 이번 실행이 쓴 5시간·7일 사용률, 실행이 끝난 때의 사용률과 초기화 시각. `cronreport.py` 가 `logs/usage.jsonl` 에 남긴 기록을 읽으며, 기록이 없으면 칸이 없다.

메일 아래쪽에는 **실행 환경** 칸이 붙는다(개발·서비스 서버 모두, `sysinfo.py`): 컴퓨터 이름·OS, 루프백을 뺀 모든 IP, `REPORT_URL` 이름의 IP, 작업 폴더, 소스와 DB 백업의 git(브랜치·커밋·태그·원격·수정 수), 실행 계정(id), 프로세스. 외부 서비스에는 묻지 않는다. 확인: `uv run sysinfo.py`.
본문 위쪽에는 cron 작업의 시작 시각, 끝 시각(메일을 보내는 시각), 걸린 시간, 종료코드를 적는다(`make mail-report` 처럼 손으로 보내면 보낸 시각만).
바뀐 내용은 갱신 전 사본 `data/watchlater.db.bak` 과 지금 DB 를 비교해 만든다. 첨부와 본문의 키·비밀번호·토큰 값은 `***` 로 가린다.

| 역할 | 보내는 때 | 보내는 방법 |
|---|---|---|
| 개발 및 AI 실행 서버 | `run_skill.sh` 가 끝날 때마다(실패 포함) | 사내 SMTP 릴레이. `.env` 에 `GMAIL_SENDER`·`GMAIL_APP_PASSWORD` 가 있으면 같은 메일을 Gmail 로도 보냄(받는 곳은 아래 Gmail 규칙과 같음). 한쪽이 실패해도 다른 쪽은 보냄 |
| 서비스 서버 | 새 백업을 반영했을 때, 새로운 실패가 생겼을 때(같은 실패는 한 번만) | Gmail (앱 비밀번호). 받는 곳은 `GMAIL_TO`, 없으면 `GMAIL_SENDER` (`MAIL_TO` 는 사내 릴레이 전용) |

설정은 프로젝트 폴더의 `.env` (권한 600, 심볼릭 링크도 됨, git 에 올리지 않음). 설정이 없으면 보내지 않고 넘어간다.

```
# 개발 서버                      # 서비스 서버
SMTP_HOST=<릴레이 주소>          GMAIL_SENDER=<주소>@gmail.com
SMTP_PORT=25                     GMAIL_APP_PASSWORD=<앱 비밀번호>
MAIL_FROM=<보내는 주소>          GMAIL_TO=<받는 주소, 없으면 GMAIL_SENDER>
MAIL_TO=<받는 주소, 쉼표 구분>
REPORT_URL=<메일의 '리포트 열기' 주소, 선택>
```

`make mail-dry`(보내지 않고 `data/mail-preview.html` 생성) · `make mail-report`(지금 보내기) · `YT_NO_MAIL=1 ./run_skill.sh`(이번 실행만 안 보냄)

## 평가 지수

계산은 `evalscore.py` 한 곳에서 한다(DB 의 `checks` 만 읽음).

- 적중 점수(0~100) = (적중×100 + 부분×50) ÷ (적중+부분+빗나감). 채널·인물·카테고리 등 묶음은 판정 5건 미만(`MIN_JUDGED`)이면 '표본 부족', 영상 하나는 1건부터 점수.
- 판정/전체 = 지금까지 판정한 수 / 전체 확인 항목 수. 적중·부분·빗나감은 열을 나눠 개수와 비율을 보여 준다.
- `stats.html`·`stats_channels.html`: 전체 지수, 주 카테고리·점수 범위 필터. 두 페이지 모두 영상 수/적중 점수/적중 수 정렬(`stats.html` 은 모든 표에 적용, '기본 순서'로 되돌림). 이름을 펼치면 최근 영상 3개(`stats.SHOW` 를 바꾸면 늘어남).
- `checks_done.html`: 전체 지수, 출처 영상의 적중 점수 범위 필터.
- `browse.html`: 영상 카드의 '나중에 확인할 것' 옆에 결과 표시(날짜 페이지도 같은 카드), 확인 상태·점수 범위 필터.
- 인물의 점수는 그 인물이 나온 영상의 예측 합계이며, 본인의 예측만 가려낸 것이 아니다.
