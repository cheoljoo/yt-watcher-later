# yt-watcher-later 작업 규칙

## 새 글 페이지를 만들 때 (별도 요청이 없어도 지킨다)
New Business·지표 연결·투자 방식 정리처럼 내용이 git 의 코드에 있는 글 페이지는:

1. `report.write_article(key, 제목, 본문, 아이콘, con, llm=모델명, code=[파일…])` 으로 쓴다. `code` 는 본문·계산·가정값이 들어 있는 `.py` 파일 전부이며 페이지에 파일별 마지막 커밋 번호·GitHub 링크로 표시된다(커밋하지 않은 수정이 있으면 '(커밋 전)'). `llm` 은 본문을 실제로 쓴 AI 모델(예: `Claude Sonnet 5.5`)이며 페이지에 표시된다. 추측하지 말고 지금 작업 중인 모델명을 적고, 다른 모델이 글을 크게 고치면 `A · B` 로 함께 적는다. `report.page()` + `write_text()` 로 직접 쓰지 않는다.
   그러면 댓글 칸, DB 의 기존 댓글, 저장(DB, 서비스 서버에서는 inbox jsonl 도), AI 응답, 백업이 따로 할 일 없이 적용된다.
2. `key` 는 파일 이름이자 댓글이 저장되는 키다. 영문·숫자·`_`·`-` 만 쓰고, 공개한 뒤에는 바꾸지 않는다(바꾸면 기존 댓글이 안 보인다).
3. `report.build_all()` 에서 만들어지게 하고, 홈 사이트 맵(`report.how_block`)에 넣는다. New Business 와 지표 연결은 날짜(`META['date']`, 사례의 `"date"`)로 최근 3개와 전체 개수가 자동 표시되므로 사이트 맵을 직접 고치지 않는다.
4. 목록의 선택 칸(주제·기간·작성 AI)은 `listfilter.py` 가 만든다. 글에는 `tags` 를 넣는다(`META['tags']`, 사례의 `"tags"`).
5. New Business 글(`newbiz.ARTICLES`, `META['llm']`, `META['code']`=글 파일 밖의 계산 파일)과 지표 연결 사례(`linkage_data.CASES`, `"llm"`)는 목록에 추가하면 위 항목이 자동으로 된다.

액션 보고서(`action_report.py`)는 `action_reports/` 에 만들고 git 에 자동 commit·push 한다(사용자 결정: 저장소가 공개이고 의견·느낀 점이 함께 공개됨을 알고 있음). 그 밖의 의견·댓글·DB 내용은 git 에 올리지 않는다.

목록 페이지와 DB 로 만드는 페이지(영상 카드·지표·확인 항목·부자들 등)에는 댓글 칸을 붙이지 않는다. 예외: 액션 보고서(`reports/action_reports/`)는 글 페이지이므로 같은 댓글 칸을 붙인다(키 `ar_<파일 이름>`, git 의 `action_reports/` 원본에는 넣지 않음).
사람이 읽는 긴 글 HTML 을 새 종류로 만들면 DB 로 만들더라도 댓글 칸(`comments.block`)을 붙인다. 하위 폴더 페이지는 `base='../'` 를 준다.

## 사용자 입력을 새로 추가할 때
`opinion_server.py` 의 `POSTS`, `inbox.TYPES`, `inbox_apply.apply_event` 를 함께 고친다. 하나라도 빠지면 서비스 서버의 입력이 개발 서버 DB 에 반영되지 않는다.
