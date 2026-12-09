"""서비스 소개 및 이용 가이드 페이지 (reports/guide.html).

사이트 맵 스냅샷·각 메뉴 설명과 서비스 등록용 기본 정보·제작 계기·이용 방법·미리보기 이미지를 정리한다.
report.build_all() 에서 호출되며 report.write_article() 규칙(댓글·코드 출처·모델 표시)을 따른다.
"""
import db as D


def build(con=None):
    import report as R
    con = con or D.connect()
    css = """<style>
.gd-box{background:var(--bg);border:1px solid var(--bd);border-radius:8px;padding:10px 14px;margin:8px 0;white-space:pre-wrap;font-size:14px}
.gd-img{max-width:100%;height:auto;border:1px solid var(--bd);border-radius:10px;display:block;margin:8px 0;box-shadow:0 2px 8px rgba(0,0,0,.08)}
.gd-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(260px,1fr));gap:12px;margin-top:10px}
.gd-shot{border:1px solid var(--bd);border-radius:10px;padding:8px;background:var(--bg)}
.gd-shot img{width:100%;height:auto;border-radius:6px;display:block}
.gd-shot small{display:block;margin-top:6px;color:var(--mu)}
.gd-step{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:10px;margin:10px 0}
.gd-step>div{border:1px solid var(--bd);border-radius:10px;padding:12px;background:var(--bg)}
</style>"""

    sitemap_rows = [
        ("📊 지표", "지표 대시보드 (`indicators.html`)", "영상에서 추출한 거시·시장 지표(금리·환율·물가·신용 등)의 설명, 기준값, 최신 시세, AI 의미 해석을 국가·분류·Who 별로 조회합니다."),
        ("📊 지표", "지표 추이 (`indicator_trends.html`)", "수집 중인 시세·경제 지표의 날짜별 시계열 그래프와 주요 변동일(주별 큰 일), 상황 설명을 확인합니다."),
        ("📊 지표", "지표 연결(복합지수) (`linkage.html`)", "단일 지표가 아니라 서로 이어진 여러 지표를 한 묶음으로 연결해 분석하는 사례 모음입니다."),
        ("📊 지표", "선행지수 정리 (`leading.html`)", "선행지표들의 방향, 투자 의견, 시차 슬라이더가 포함된 선행 관계 그래프를 보여줍니다."),
        ("🎬 투자 방식", "서대리TV / 김영익 교수 / 서준식 교수", "주요 투자자·교수의 투자 원칙, 국면별 자산배분 비중, 매매 이력·채권형 주식 계산기를 현재 시장 지표와 연결해 보여줍니다."),
        ("💡 New Business", "사업 아이템 조사 (`newbiz.html`)", "수집·조사된 신규 사업 아이템의 시장성·수익 모델·한 줄 판단을 정리해 둡니다."),
        ("📑 액션 보고서", "액션 보고서 목록 (`action_report_list.html`)", "사용자가 '직접 해보기' 메모에서 심층 조사를 요청하면 AI가 웹 검색으로 작성한 별도 보고서를 모으고 PREVIEW/SELECTED/DROP 으로 분류합니다."),
        ("💰 부자들", "부자들 (`rich.html`)", "한국 부자들의 투자 방법을 자산 구간별(10억~100억, 100억~300억)로 매일 3건씩 요약해 쌓습니다."),
        ("✅ 나의 확인 사항", "앞으로 확인할 것 / 확인한 것 (`checks_pending.html` · `checks_done.html`)", "영상 속 시장 전망·예측과 확인 시점을 등록해 두고, 시점이 도래하면 AI가 실제 결과를 검증(적중/부분적중/빗나감/판단불가)한 뒤 적중 점수로 집계합니다."),
        ("✅ 나의 확인 사항", "나와 AI 의견 (`opinions.html`)", "사용자가 영상·부자들·TODO 항목에 남긴 내 의견과 그에 대한 AI의 웹 조사 답변을 모아 봅니다."),
        ("✅ 나의 확인 사항", "액션 (`actions.html`)", "동영상·내 의견 중 '직접 해볼 것'으로 표시한 항목, 실행 계획('무엇을 직접 해볼 것인가'), 처리완료(Action Done) 상태를 관리합니다."),
        ("✅ 나의 확인 사항", "인상 깊은 영상 (`highlights.html`)", "⭐ 별표로 표시한 영상과 상세 분석 내용을 왼쪽 목록·오른쪽 상세 구조로 열람합니다."),
        ("✅ 나의 확인 사항", "형광펜 (`markers.html`)", "본문에서 드래그해 칠한 5가지 색 형광펜 문장을 색·종류·Who·기간·검색어로 모아 보고 수정·삭제합니다."),
        ("✅ 나의 확인 사항", "TODO (`todo.html`)", "프로젝트에서 앞으로 만들 기능을 정리해 두고 의견·액션을 달 수 있습니다."),
        ("📈 나의 성향", "시청 성향 (`stats.html` · `stats_channels.html`)", "시청·분석한 영상 기준 많이 보는 채널·인물 TOP 30, 카테고리별 영상 수와 예측 적중 점수를 집계합니다."),
        ("🗂️ 리포트", "실행별 리포트 · 큰 경제 사건 (`daynews.html`) · 날짜·주제별 보기 (`browse.html`) · 태그별 보기 (`tags.html`) · 전체 데이터 (`watchlater.json`)", "매일 실행된 요약 리포트, 전날 한국·해외 가장 큰 경제 사건, 업로드순/주제별/태그별 전체 영상 탐색 및 JSON 다운로드를 제공합니다."),
    ]
    smap_table = (
        "<table><tr><th>영역</th><th>메뉴 (페이지)</th><th>무엇을 의미하나요?</th></tr>"
        + "".join(f"<tr><td><b>{g}</b></td><td>{m}</td><td>{d}</td></tr>" for g, m, d in sitemap_rows)
        + "</table>"
    )

    body = css + f"""
<p class=meta><a href='index.html'>🏠 홈으로</a> · <a href='markers.html'>🖍️ 형광펜</a> · <a href='opinions.html'>💬 나와 AI 의견</a> · <a href='actions.html'>🎯 액션</a></p>

<section class=card>
  <h3>🗺️ 1. 사이트 맵 &amp; 스냅샷</h3>
  <p class=meta>홈 화면의 <b>🗺️ 사이트 맵</b>을 펼쳤을 때의 실제 스냅샷과 각 메뉴가 담고 있는 내용입니다.</p>
  <a href='guide_sitemap.png' target=_blank><img class=gd-img src='guide_sitemap.png' alt='사이트 맵 스냅샷'></a>
  {smap_table}
</section>

<section class=card>
  <h3>📝 2. 서비스 기본 정보</h3>
  <table>
    <tr><th style='width:180px'>서비스 이름 *</th><td><b>YouTube Watch Later 리포트</b> <span class=meta>(약칭: WL 리포트)</span></td></tr>
    <tr><th>한 줄 소개 * <span class=meta>(60자 이내)</span></th><td><b>유튜브 경제·투자 영상을 매일 자동 요약·지표 추적·사후 검증하는 리포트</b> <span class=meta>(42자)</span></td></tr>
    <tr><th>분류 *</th><td>생산성 / 금융·투자 리서치 / AI 자동화</td></tr>
    <tr><th>제작자명 *</th><td><b>Charles Lee</b></td></tr>
    <tr><th>세부 유형 *</th><td>웹서비스 (AI 기반 유튜브 투자 영상 요약·거시지표·사후 검증 대시보드)</td></tr>
  </table>
</section>

<section class=card>
  <h3>💡 3. 상세 · 제작 계기</h3>
  <h4>이런 분들께 꼭 필요합니다</h4>
  <div class=gd-box>유튜브 '나중에 볼 동영상'에 경제·투자 영상을 쌓아만 두는 분, 영상 속 시장 전망이 실제로 맞았는지 사후 검증하고 싶은 분, 거시경제 지표와 투자 대가들의 전략을 한눈에 추적하고 싶은 분</div>

  <h4>상세 설명</h4>
  <div class=gd-box>YouTube '나중에 볼 동영상' 재생목록에 담아 둔 경제·AI·투자 영상을 매일 새벽 자동으로 수집하고 자막·메타데이터를 분석해 구조화된 리포트로 정리하는 웹서비스입니다.

단순 요약에 그치지 않고 다음 기능을 제공합니다.
1) 영상에서 언급된 핵심 거시·시장 지표를 자동 추출·시세 연동(FRED, ECOS, R-ONE, Yahoo, KRX 등) 및 추이 그래프 제공
2) 영상 속 시장 전망과 예측을 '확인할 항목'으로 등록해 두고, 확인 시점이 오면 AI가 웹 검색으로 적중 여부를 자동 사후 판정
3) 본문 문장 형광펜(작성자 툴팁 포함), 나의 의견 작성 + AI 후속 답변, '무엇을 직접 해볼 것인가' 액션 관리 및 심층 보고서 생성</div>

  <h4>왜 이 서비스를 만들게 되셨나요? * <span class=meta>(메이커가 만든 이유)</span></h4>
  <div class=gd-box>내가 쓰려고 만들었는데, 유튜브 '나중에 볼 동영상'에 쌓아 둔 투자·경제 영상을 매일 정리하고 과거 영상 속 예측이 실제로 맞았는지 추적하는 기능이 주변에서도 유용하다는 이야기를 들어 공개하게 되었습니다.</div>
</section>

<section class=card>
  <h3>🌐 4. 제공 채널 · 주소 · 가격</h3>
  <table>
    <tr><th style='width:180px'>제공 채널</th><td><b>웹서비스</b> (브라우저에서 바로 실행)</td></tr>
    <tr><th>웹 주소 · 바로 써보기 *</th><td><a href='http://psncs.iptime.org/yt_watch_later/' target=_blank rel=noopener>http://psncs.iptime.org/yt_watch_later/</a></td></tr>
    <tr><th>가격</th><td><b>무료</b></td></tr>
  </table>
</section>

<section class=card>
  <h3>🚀 5. 이용 방법 (1~3단계)</h3>
  <div class=gd-step>
    <div><b>1단계 · 바로 둘러보기</b><p class=meta>링크(<code>http://psncs.iptime.org/yt_watch_later/</code>)를 열고 회원가입 없이 홈·일일 리포트·지표 대시보드·확인한 것 결과를 바로 탐색합니다.</p></div>
    <div><b>2단계 · 로그인 및 기록</b><p class=meta>의견 저장, 형광펜 칠하기, 🎯 직접 해보기, ⭐ 별표 등 나만의 기록이 필요할 때 이메일·비밀번호로 간단히 계정을 만들고 로그인합니다.</p></div>
    <div><b>3단계 · AI 후속 답변·검증 추적</b><p class=meta>남긴 의견·확인 항목·실행 계획은 다음 새벽 실행에서 AI 답변·사후 적중 판정과 함께 누적되어 내 대시보드(Who 필터)에서 모아 봅니다.</p></div>
  </div>
</section>

<section class=card>
  <h3>🖼️ 6. 이미지 · 영상 (등록용 캡처 포함)</h3>
  <p class=meta>외부 서비스 등록 양식에 바로 업로드해 사용할 수 있도록 실제 화면을 비율에 맞게 캡처·생성해 두었습니다.</p>
  <div class=gd-grid>
    <div class=gd-shot><a href='guide_cover.png' target=_blank><img src='guide_cover.png' alt='커버 이미지 16:10'></a><small><b>커버 이미지 (16:10 · 1280×800)</b><br><code>reports/guide_cover.png</code></small></div>
    <div class=gd-shot><a href='guide_icon.png' target=_blank><img src='guide_icon.png' alt='로고 아이콘 1:1' style='max-width:180px;margin:0 auto'></a><small><b>로고 아이콘 (1:1 · 512×512)</b><br><code>reports/guide_icon.png</code></small></div>
    <div class=gd-shot><a href='guide_sitemap.png' target=_blank><img src='guide_sitemap.png' alt='사이트 맵'></a><small><b>미리보기 1 · 사이트 맵</b><br><code>reports/guide_sitemap.png</code></small></div>
    <div class=gd-shot><a href='guide_indicators.png' target=_blank><img src='guide_indicators.png' alt='지표 대시보드'></a><small><b>미리보기 2 · 지표 대시보드</b><br><code>reports/guide_indicators.png</code></small></div>
    <div class=gd-shot><a href='guide_trends.png' target=_blank><img src='guide_trends.png' alt='지표 추이'></a><small><b>미리보기 3 · 지표 추이 그래프</b><br><code>reports/guide_trends.png</code></small></div>
    <div class=gd-shot><a href='guide_checks.png' target=_blank><img src='guide_checks.png' alt='확인한 것'></a><small><b>미리보기 4 · 확인한 것(사후 검증)</b><br><code>reports/guide_checks.png</code></small></div>
    <div class=gd-shot><a href='guide_opinions.png' target=_blank><img src='guide_opinions.png' alt='나와 AI 의견'></a><small><b>미리보기 5 · 나와 AI 의견</b><br><code>reports/guide_opinions.png</code></small></div>
    <div class=gd-shot><a href='guide_markers.png' target=_blank><img src='guide_markers.png' alt='형광펜 모음'></a><small><b>미리보기 6 · 형광펜 모음</b><br><code>reports/guide_markers.png</code></small></div>
    <div class=gd-shot><a href='guide_browse.png' target=_blank><img src='guide_browse.png' alt='날짜·주제별 보기'></a><small><b>미리보기 7 · 날짜·주제별 보기</b><br><code>reports/guide_browse.png</code></small></div>
  </div>
  <p class=meta style='margin-top:10px'><b>소개 영상 (YouTube URL · 선택):</b> 아직 등록된 소개 영상이 없습니다. 추후 소개 영상을 제작하시면 링크를 추가해 바로 재생 플레이어로 노출할 수 있습니다.</p>
</section>
"""
    R.write_article("guide", "서비스 소개 및 이용 가이드", body, "📘", con, llm="Gemini 4 Hydrogen", code=["guide.py", "report.py"])


if __name__ == "__main__":
    build(); print("reports/guide.html 생성")
