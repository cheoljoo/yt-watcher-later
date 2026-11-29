"""New Business 글 1: 태양광 발전 사업 (2026-11-27 조사). 수치의 출처는 SOURCES 번호로 표시한다. 수익 계산식은 newbiz_model.py."""
import json
from html import escape as e
import newbiz as N
import newbiz_model as M

META = dict(code=["newbiz_model.py"], llm="Claude Sonnet 5.5", slug="solar", date="2026-11-27", title="태양광 발전 사업", tags=["에너지", "부동산·설비 투자", "정책"],
    verdict="자기 땅·지붕과 계통 여유가 있으면 검토 가치. 정부가 '수익'을 보장하지는 않음",
    summary="100kW 를 약 1.4억 원에 지어 20년 고정단가(147원/kWh)로 팔면 연 매출 약 1,900만 원, 사업 IRR 약 8%(세전)로 계산된다. 다만 빚 상환이 시작되는 6년차에는 손에 남는 돈이 월 10여만 원까지 줄고, 단가·땅 임차료에 따라 적자가 된다.",
    points=["2027년부터 제도가 바뀐다: REC 현물시장 대신 입찰로 20년 고정가격 계약(태양광 연 4회 이내)",
            "민자도로의 옛 최소수입보장(MRG) 같은 수익 보장은 없다. 보장되는 것은 낙찰받은 단가뿐",
            "가장 큰 관문은 수익률보다 전력망 접속(계통). 2026년 5월 접속 대기 3,546MW",
            "2026-12-31까지 발전사업 허가를 받으면 기존 제도(RPS)에 들어갈 수 있어 시한이 약 한 달 남음"])

# (번호, 종류, 제목, URL, 요약)
SOURCES = [
 # 정책·시장
 ("언론", "재생에너지 계약시장 설명회 — 20년 고정가격, 태양광 연 4회 입찰 (전자신문, 2026-11-27)", "https://www.etnews.com/20261127000171",
  "RPS 를 경쟁입찰 계약시장으로 전환. 낙찰자는 한전과 원칙 20년 계약, SMP 와 계약가의 차액 정산, 500kW 이하 별도 시장·통합사업자, 접속권을 낙찰과 연계 검토, REC 현물시장은 2029년 말까지."),
 ("언론", "RPS 이후 장기계약시장 윤곽 (인더스트리뉴스, 2026-11-27)", "https://www.industrynews.co.kr/news/articleView.html?idxno=90356",
  "고시 제정안은 실무 초안. 2026년 말까지 발전사업 허가를 받고 2027-12-31까지 사용전검사를 마치면 기존 RPS 진입 가능. 상한가격 금액은 미정. 12월 행정예고, 2027년 상반기 첫 입찰."),
 ("업체 블로그", "2026년 1차 태양광 고정가격계약 입찰 결과 (해줌, 2026-10-14)", "https://blog.haezoom.com/notice_58/",
  "평균 낙찰가 146,920원/MWh(2025년 상반기 154,655원보다 약 5% 낮음). 1,000MW 공고에 893MW 접수(미달), 863MW 선정."),
 ("언론", "태양광 입찰 상한가 147.686원, 탄소 1등급 모듈 우대 (한국경제, 2026-07-16)", "https://www.hankyung.com/article/202607168833i",
  "상한가 약 5% 인하. 탄소검증 1등급 모듈 16원/kWh, 2등급 7원 우대. 평균 계약가격은 2017~2019년 180원 안팎, 2021년 130원대, 최근 150원 안팎."),
 ("공공", "전력거래소 월별 SMP", "https://www.kpx.or.kr/smpMonthly.es?mid=a10404080300&device=pc", "육지 SMP 월평균. 2025년 12월 90.43원 → 2026년 8월 148.39원 → 10월 110.05원."),
 ("공공", "전력거래소 연도별 SMP", "https://www.kpx.or.kr/smpYearly.es?mid=a10606080400device%3Dpc", "육지 연평균 2021년 93.98, 2022년 196.04, 2023년 167.0, 2024년 128.33, 2025년 112.73원."),
 ("업체 블로그", "2026년 11월 3주차 SMP·REC (해줌)", "https://blog.haezoom.com/smprec_202611week3/", "11/16~22 육지 SMP 131.41원/kWh, REC 평균 71,074원/REC."),
 ("공공", "연도별 누적 태양광 설비용량 (재생에너지 클라우드플랫폼)", "https://recloud.energy.or.kr/present/sub3_2_2.do", "2018년 5,719MW → 2025년 29,735MW."),
 # 지원
 ("공공", "2026년 재생에너지 금융지원 공고(수정) (한국에너지공단, 2026-03-27)", "https://www.knrec.or.kr/biz/pds/businoti/view.do?no=6364",
  "지원비율 중소기업(개인·협동조합 포함) 80% 이내, 햇빛소득마을·산단/공장 태양광은 +5%p. 탄소배출 655kgCO2/kW 이하 모듈만 지원. 금리·상환조건은 첨부 공고문 확인 필요."),
 ("업체 블로그", "2026 햇빛소득마을 공모 자격·혜택 (해줌, 2026-04-09)", "https://blog.haezoom.com/notice_43/",
  "설치비의 최대 85% 융자(1.75%), 마을 자체 재원 15% 이상, 300~1,000kW, 주민 동의율 70~100%(가구 수에 따라)."),
 ("공공", "2026년 햇빛소득마을 선정공모 (정책브리핑)", "https://www.korea.kr/news/policyNewsView.do?newsId=148962030&call_from=rsslink", "마을 협동조합 대상, 500개 이상 목표. 1·2차 접수는 마감(3차 여부는 시·군에 확인)."),
 ("언론", "영농형 태양광법 국회 통과 (뉴스핌, 2026-05-07)", "https://www.newspim.com/news/view/20260507001282",
  "실경작 농업인·주민참여협동조합이 사업 주체. 농업진흥지역 밖 원칙(재생에너지지구는 예외), 영농 의무 위반 시 사업권 취소 가능."),
 ("언론", "태양광 이격거리 상한 200m (아시아경제, 2026-08-11)", "https://view.asiae.co.kr/article/2026081110062853200",
  "지자체는 주거지역에서 최대 200m까지만 규제 가능, 도로 기준 불가. 주민참여형·지붕형·자가소비용은 적용 제외. 근거법 2026-09-18 시행."),
 # 위험
 ("언론", "출력제어와 접속 대기 (뉴스펭귄, 2026-10-28)", "https://www.newspenguin.com/news/articleView.html?idxno=22345",
  "2025년 출력제어 169.8GWh, 2026년 1~5월 161.8GWh. 접속 대기 3,546MW(호남 2,298MW). 154kV 변전소 신설에 평균 74개월."),
 ("언론", "호남권 출력제어 폭증 (한국경제, 2026-08-04)", "https://www.hankyung.com/article/202608043213i", "호남 출력제어 2025년 83,944MWh → 2026년 상반기 84,784MWh. 보상 관련 언급 없음."),
 ("전문가 글", "태양광발전소 분양사기 — 계약 전 확인할 것 (법률사무소 솔라리스, 2026-08-19)", "https://www.energy-solarislaw.net/solar-power-plant-scam-prevention/",
  "등기·지목·발전사업허가·개발행위허가·한전 접속을 서류로 확인. 대금은 인허가·공정에 연동, 불허 시 반환 조항. 장기 확정수익은 누구도 보장 불가."),
 # 사례
 ("언론", "신안 햇빛연금 (아시아투데이, 2026-06-15)", "https://www.asiatoday.co.kr/kn/view.php?key=20260615010005065",
  "안좌 288MW(총사업비 약 5,600억 원, 발전소 측 설명 연매출 800~850억). 햇빛연금 누적 223.2억 원, 조합원 13,284명."),
 ("언론", "김해 전국 1호 햇빛소득마을 준공 (경향신문, 2026-11-26)", "https://www.khan.co.kr/article/202611261254001",
  "고속도로 비탈면 997kW, 사업비 14.8억 원, 연평균 매출 2억 원 추산. 수익은 원리금 상환·유지보수·마을 복지에 사용."),
 ("공공", "민자도로 최소운영수입보장 2009년 폐지 (국토부 설명, 정책브리핑)", "https://www.korea.kr/news/policyNewsView.do?newsId=148818099", "통행 수입이 모자라면 정부가 메워 주던 MRG 는 2009년 폐지, 이후 사업에는 적용하지 않음."),
 # 영상 (자동 자막으로 내용 확인)
 ("영상·시공업체", "RPS 폐지 공청회 정리 — 100kW 미만 1.2 가중치 폐지 (짐컴퍼니, 2026-10-18)", "https://www.youtube.com/watch?v=ce01RPvrFD4",
  "9/30 공청회 내용: 가중치는 '우대가격'으로 바뀌고 점차 축소, 용량별 차등(소규모 1.2) 폐지, 500kW 이하 별도 시장, 올해 허가를 받으면 기존 제도 진입."),
 ("영상·업체", "RPS 폐지, 무엇이 바뀌나 (이노에너지, 2026-10-01)", "https://www.youtube.com/watch?v=GCMBjeJke7M",
  "현물 거래자는 2029년까지 유지, 전환계약 기간은 20년에서 운영 기간을 뺀 만큼. 신규 사업자는 계약시장이나 직접 PPA 만 선택 가능."),
 ("영상·시공업체", "130원 계약이면 발전사업 못 합니다 (짐컴퍼니, 2026-11-17)", "https://www.youtube.com/watch?v=VaDX0ZmvIik",
  "토지 태양광 대출 시중금리가 5.8%까지 올랐다고 설명. 20년 고정계약은 금리 부담을 낮출 수 있으나 130원 수준이면 사업성이 없다는 의견. 이격거리 완화로 토지 문의 증가."),
 ("영상·시공업체", "노후자금 2억 태양광, 1년 만에 벌어진 일 (짐컴퍼니, 2026-08-08)", "https://www.youtube.com/watch?v=keim9Fw6NwE",
  "월 수익은 겨울 100만 원~여름 250만 원 이상으로 크게 흔들린다. 현물시장 가격 위험, 태풍 피해와 보험 자기부담 설정을 확인하라는 사례."),
 ("영상·시공업체", "영농형 태양광 1억 2천, 자기 돈 2천만 원 (짐컴퍼니, 2026-09-20)", "https://www.youtube.com/watch?v=Tflg6WXtzXI",
  "농지 약 1,000평(차광 30%)에 100kW, 설치비 약 1.2억 원(추정, 실적 없음), 원리금 뒤 월 70~80만 원 예상. 에너지지구 지정·농업인 요건 필요."),
 ("영상", "2026년 태양광 100kW 수익 정산 (햇살누리, 2026-01-21)", "https://www.youtube.com/watch?v=4GvYI-phLyE",
  "설치 1.1억·대출 80%·1.75% 가정, 월 매출 약 240만 원(지붕 가중치 1.5 기준), 안전관리 월 15만·보험 5만·통신 1만, 인버터는 약 10년 주기 교체. 낙관적 가정."),
 ("영상", "태양광 업자가 이 말을 했다면 사기 (태양광 연구하는 남자, 2025-09-04)", "https://www.youtube.com/watch?v=jNukne6tY2o",
  "선로 용량 부풀리기, 설치 불가 농지에 계약금 편취, 해지 불가 토지 임대 계약, 계통연계 전 잔금 요구의 네 가지 사례."),
 ("영상·뉴스", "햇빛소득마을, 선정돼도 걸림돌 (KBS 경남, 2026-09-13)", "https://www.youtube.com/watch?v=Bp53lrdcOBg",
  "전국 선정 86곳 중 77곳이 조건부. 선로(계통)가 없어 착공하지 못하고 토지 사용 승낙 기한이 걱정."),
 ("영상·뉴스", "햇빛소득마을 태반이 조건부 (원주MBC, 2026-10-12)", "https://www.youtube.com/watch?v=sTSV5yJkwUQ",
  "강원 2차 선정 42곳 중 즉시 추진 가능은 1곳. ESS 를 붙이면 마을 부담이 커짐."),
 ("영상·뉴스", "발전 지침 따랐다가 손해 — 출력제어 (MBC, 2023-08-19)", "https://www.youtube.com/watch?v=WFRwr9AzwXk",
  "제주의 한 발전소는 한 해 30여 차례 정지돼 2천만 원 피해. 보상 규정이 없다는 문제 제기(2023년 보도)."),
 # 땅값·임대료 (2026-11-29 조사)
 ("분석 사이트", "전남 함평군 태양광 사업성 — 지목별 평당 실거래가 (renewables.co.kr, 2026.5 기준)", "https://renewables.co.kr/region/jeonnam/hampyeong-gun",
  "태양광 적합 필지 평균 평당 79,711원(57필지). 전 77,247원, 답 95,819원, 임야 14,844원, 잡종지 164,344원. 사이트 자체 보정값이라 실거래가 원자료 확인 필요."),
 ("업체", "태양광 농지 임대료 지급 조건 (휴먼종합개발, 게시일 없음)", "https://humandc.com/LeasePay", "1MW 기준 제시: 20년 매년 지급 평당 약 10,000원, 5년 선납 약 8,000원, 10년 선납 약 6,000원."),
 ("업체 블로그", "태양광 임대료 시세와 계약 체크포인트 (루멘브릿지, 2026-06-10)", "https://lumenbridge.co.kr/blog/solar-land-rent-price",
  "전남 농촌에서 통용되던 시세 평당 연 1,500원, 업체 제안 평당 임대료 6,000원(+발전 수익 4,000원) 사례. '평당 얼마'로 일반화하기 어렵다고 설명."),
 ("언론", "영농형 햇빛연금 실험 — 전남 (단비뉴스, 2024-12-24)", "https://www.danbinews.com/news/articleView.html?idxno=28432", "보성 영농형 99.7kW 부지 867평. 당시 평당 임대료 1,500원, 제안 6,000원."),
]
_BY_URL = {s[2]: i + 1 for i, s in enumerate(SOURCES)}


def ref(*urls_part):
    """URL 일부로 출처 번호를 찾아 [n] 링크를 만든다."""
    out = ""
    for part in urls_part:
        n = next(i + 1 for i, s in enumerate(SOURCES) if part in s[2])
        out += f"<sup><a href='#src{n}'>[{n}]</a></sup>"
    return out


def table(head, rows, right=()):
    cls = lambda i: " class=r" if i in right else ""
    return ("<div class=wide><table><tr>" + "".join(f"<th{cls(i)}>{h}</th>" for i, h in enumerate(head)) + "</tr>"
            + "".join("<tr>" + "".join(f"<td{cls(i)}>{c}</td>" for i, c in enumerate(r)) + "</tr>" for r in rows) + "</table></div>")


def _won(v): return f"{v:,.0f}"
def _yr(v): return "20년 내 불가" if v is None else f"{v:.1f}년"


CASES = [("땅 매입 · 대출 없음", True, 0), ("땅 매입 · 설비 대출 80%", True, 80), ("땅 임차 · 대출 없음", False, 0), ("땅 임차 · 설비 대출 80%", False, 80)]


def _cross(r): return "20년 안에 없음" if r["cross"] is None else f"<b>{r['cross']:.1f}년</b>"
def _cross_s(buy, loan, **kw):
    c = M.compare(buy, loan, **kw)["cross"]
    return "없음" if c is None else f"{c:.1f}년"


def land_section():
    L = M.LAND
    res = [(n, M.compare(b, l)) for n, b, l in CASES]
    net = M.deposit_rate() * 100
    h = ("<h2 id=k>4-1. 땅을 살 때·빌릴 때 — 같은 돈을 4% 예금에 넣는 것과 언제 교차하나</h2>"
         f"<p class=meta>2026-11-29 추가. 지방(전남 등) 지상형 100kW 기준. 예금은 세전 {L['deposit']:.0f}%에서 이자소득세 {L['dep_tax']}%를 뗀 <b>세후 {net:.2f}%</b> 복리. "
         "태양광도 세금을 뗀 뒤 비교한다. <b>교차점</b> = 그 해에 손에 쥘 수 있는 돈(모은 현금 + 땅을 판 값 − 남은 대출)이 예금을 앞서기 시작해 20년까지 계속 앞서는 시점.</p>"
         "<h3>가정</h3>"
         + table(["항목", "기준값", "근거"], [
             ["부지 면적", f"{L['pyeong']}평", "보성 영농형 99.7kW 가 867평" + ref("danbinews") + ". 일반 지상형은 더 작게 보고 600평으로 가정"],
             ["땅값(지방)", f"평당 {L['land']:.0f}만 원 → {L['pyeong'] * L['land']:,.0f}만 원", "전남 함평 태양광 적합 필지 평균 약 8만 원" + ref("hampyeong")],
             ["임대료(지방)", f"평당 연 {L['lease'] * 10000:,.0f}원 → 연 {L['pyeong'] * L['lease']:,.0f}만 원, 20년 고정", "업체 제안 6,000~10,000원" + ref("humandc") + ", 농사용 통용 시세 1,500원 사례" + ref("lumenbridge")],
             ["살 때 비용", f"취득세·등기·중개 {L['buy_cost']:.1f}%", "가정(농지 외 토지 취득세 4.6% + 중개 등)"],
             ["부지 조성", f"전용 부담금·토목 {L['prep']}만 원", "가정. 매입·임차 모두 사업자 부담으로 봄"],
             ["땅 보유·매각", f"보유세 연 {L['hold']}만 원, 땅값 변동 0%, 매각 비용 {L['sell_cost']}%, 차익에 {L['gain_tax']:.0f}%", "가정"],
             ["20년 뒤", f"철거·원상복구 {L['demolish']:,}만 원(고철값 뺀 순액), 설비 잔존가치 0", "가정"],
             ["발전소득 세금", f"{L['tax']}% (감가상각 20년·이자·임대료는 경비)", "가정. 다른 소득이 많으면 더 높아짐"],
             ["발전·단가", "147원/kWh, 설치+연계 1억 4,100만 원, 대출 1.75%·5년 거치 10년 상환", "4절과 같음. 대출은 설비에만, 땅값은 자기 돈"]])
         + "<h3>결과 (금액 만원, 세후)</h3>"
         + table(["경우", "처음 드는 내 돈", "20년 뒤 예금", "20년 뒤 태양광", "차이", "교차점", "세후 IRR"],
                 [[n, _won(r["start"]), _won(r["deposit_final"]), _won(r["final"]), f"{r['final'] - r['deposit_final']:+,.0f}", _cross(r),
                   "-" if r["irr"] is None else f"{r['irr']:.1f}%"] for n, r in res], right=(1, 2, 3, 4, 5, 6))
         + N.line_chart("예금 대비 누적 우위 (0 을 넘으면 태양광이 앞섬)", [f"{y}년" for y in range(0, 21)],
                        [(n, [round(v) for v in r["diff"]]) for n, r in res], "만원", zero=False, every=2,
                        note="대출을 쓰면 1년차에 크게 내려가는 것은 중간에 설비를 팔 수 없다고(가치 0) 보았기 때문이다."))
    bl, rl = res[1][1], res[3][1]
    h += ("<ul><li><b>대출 없이</b> 하면 땅을 사도 " + ("교차하지 않는다" if res[0][1]["cross"] is None else f"약 {res[0][1]['cross']:.0f}년이 지나야 예금을 앞선다")
          + ". 빌리면 " + ("20년 안에 예금을 넘지 못한다." if res[2][1]["cross"] is None else f"약 {res[2][1]['cross']:.0f}년이다.") + "</li>"
          f"<li><b>설비 대출 80%</b>면 땅 매입은 약 {bl['cross']:.0f}년, 임차는 약 {rl['cross']:.0f}년에 교차한다. 앞서는 것은 싼 정책금리(1.75%) 덕이라 금리가 오르면 늦어진다.</li>"
          "<li>20년 계약의 <b>대부분이 지난 뒤에야</b> 앞서므로, 중간에 그만둘 가능성이 있으면 예금이 낫다.</li></ul>")
    cols = [n for n, _, _ in CASES]
    sens = lambda label, vals: table([label] + cols, [[name] + [_cross_s(b, l, **kw) for _, b, l in CASES] for name, kw in vals], right=(1, 2, 3, 4))
    h += ("<h3>조건이 바뀌면 교차점은</h3>"
          + sens("판매 단가", [(f"{p}원", dict(price=p)) for p in (110, 130, 147, 163)])
          + sens("발전소득 세율", [(f"{t}%", dict(tax=t)) for t in (6.6, 16.5, 26.4, 38.5)])
          + sens("예금 조건", [(f"세전 4% (세후 {net:.2f}%)", {}), ("세후 4%", dict(dep_tax=0))])
          + "<h3>땅값·땅값 변동 (매입)</h3>"
          + table(["평당 땅값 (600평)", "대출 없음", "설비 대출 80%"], [[f"{v}만 원"] + [_cross_s(True, l, land=v) for l in (0, 80)] for v in (3, 8, 15, 22)], right=(1, 2))
          + table(["땅값 연 변동", "대출 없음", "설비 대출 80%"], [[f"{g:+d}%"] + [_cross_s(True, l, growth=g) for l in (0, 80)] for g in (-3, -2, 0, 2)], right=(1, 2))
          + "<h3>임대료 (임차, 600평)</h3>"
          + table(["평당 연 임대료", "대출 없음", "설비 대출 80%"], [[f"{int(v * 10000):,}원 (연 {v * 600:,.0f}만)"] + [_cross_s(False, l, lease=v) for l in (0, 80)] for v in (0.15, 0.3, 0.6, 1.0)], right=(1, 2))
          + "<p class=meta>단순화: 적자 해의 세금 이월공제·부가세·건강보험료·출력제어·고장 교체비 급증은 넣지 않았다. 해마다 남는 돈은 예금과 같은 금리로 다시 굴린다고 보았고, 모자라는 해도 같은 금리로 빌린다고 보았다. "
          "땅값은 한 지역(함평)의 값이고 임대료는 업체 제시가 중심이라, 후보 부지의 실거래가와 임대 견적으로 바꿔 다시 계산해야 한다.</p>")
    return h


def charts_market():
    smp25 = [117.11, 116.39, 113.12, 124.63, 125.5, 118.02, 120.39, 117.39, 112.9, 101.53, 94.8, 90.43]
    smp26 = [103.54, 108.52, 110.03, 118.94, 121.36, 114.11, 133.79, 148.39, 119.02, 110.05]
    labels = [f"25.{m}" for m in range(1, 13)] + [f"26.{m}" for m in range(1, 11)]
    return (N.line_chart("전력 도매가(SMP, 육지) 월평균 — 2025.1 ~ 2026.10", labels, [("SMP", smp25 + smp26)], "원/kWh", zero=False, every=3, fmt="{:,.1f}",
                         note="변동이 크다. 2026년 8월 148원 → 10월 110원." + ref("smpMonthly"))
            + N.bar_chart("SMP 연평균 — 2021 ~ 2025", [("2021", 93.98), ("2022", 196.04), ("2023", 167.0), ("2024", 128.33), ("2025", 112.73)], "원/kWh",
                          note="2022년 급등 뒤 3년 연속 하락. SMP 만 받고 팔면 이 변동을 그대로 맞는다." + ref("smpYearly"))
            + N.bar_chart("태양광 고정가격계약 평균 낙찰가(SMP+REC 1개 기준)", [("22 상", 155.3), ("23 상", 151.6), ("23 하", 150.9), ("24", 155.3), ("25 상", 154.7), ("26 1차", 146.9)], "원/kWh", fmt="{:,.1f}",
                          note="2026년 1차에서 처음 140원대. 2026년 값은 출처 확인" + ref("notice_58") + ", 2022~2025년 값은 검색 요약 기준으로 원문 대조를 하지 못했다.")
            + N.bar_chart("국내 태양광 누적 설비용량", [("2018", 5.7), ("2019", 8.7), ("2020", 12.8), ("2021", 16.8), ("2022", 19.8), ("2023", 22.5), ("2024", 25.9), ("2025", 29.7)], "GW", fmt="{:,.1f}",
                          note="설비가 늘수록 낮 시간 전력이 남아 출력제어·접속 대기가 커진다. 정부 목표는 2030년 재생에너지 100GW." + ref("sub3_2_2"))
            + N.bar_chart("전남 태양광 출력제어 횟수", [("2023", 2), ("2024", 27), ("2025", 82)], "회", note="2년 새 41배." + ref("idxno=22345")))


def body():
    base = M.simulate()
    sims = [(name, M.simulate(**kw), kw) for name, kw in M.SCENARIOS]
    spot_g, spot_r = 131.41 + 71.074 * 1.2, 131.41 + 71.074 * 1.5
    h = ("<h1>☀️ 태양광 발전 사업 — 비용·수익·정부 지원·위험·ROI</h1>"
         f"<p class=meta>조사일 2026-11-27 · 금액은 부가세·세금 전(세전) · <sup>[n]</sup>은 아래 <a href='#src'>참고 자료</a> · 이 글은 투자 권유가 아니라 검토용 자료다</p>"
         "<p class=toc><a href='#a'>결론</a><a href='#b'>제도</a><a href='#c'>정부 보장</a><a href='#d'>비용·제품</a><a href='#e'>수익·ROI</a><a href='#k'>매입·임차 vs 예금</a><a href='#f'>계산기</a><a href='#g'>시장 추세</a><a href='#h'>사례</a><a href='#i'>유의점</a><a href='#j'>시작 순서</a><a href='#src'>참고 자료</a></p>")

    # 결론
    h += ("<h2 id=a>결론부터</h2><div class=kpis>"
          f"<div class=kpi><small>100kW 총투자(땅 제외)</small><b>약 {base['invest'] / 10000:.2f}억</b><small>설치 1.3억 + 계통연계 1,100만</small></div>"
          f"<div class=kpi><small>1년차 매출 (147원)</small><b>{_won(base['rev1'])}만</b><small>하루 3.6시간 발전 가정</small></div>"
          f"<div class=kpi><small>사업 IRR 20년 (세전)</small><b>{base['irr']:.1f}%</b><small>단가 110~163원이면 {sims[3][1]['irr']:.1f}~{sims[0][1]['irr']:.1f}%</small></div>"
          f"<div class=kpi><small>투자금 회수</small><b>{base['payback']:.1f}년</b><small>대출 없이 계산</small></div>"
          f"<div class=kpi><small>6년차 월 순현금 (대출 80%)</small><b>{base['rows'][5]['cf'] / 12:,.0f}만</b><small>원금 상환 시작</small></div></div>"
          "<ul><li><b>정부가 수익을 보장하지 않는다.</b> 낙찰받으면 20년 <b>단가</b>는 고정되지만, 발전량·출력제어·고장·접속 지연은 사업자 몫이다.</li>"
          "<li><b>자기 땅이나 지붕</b>이 있고 <b>계통 접속이 서류로 확인</b>될 때 검토할 만하다. 땅을 빌리면(연 500만 원 가정) IRR 이 3% 아래로 떨어진다.</li>"
          f"<li><b>4% 예금(세후)과 비교</b>하면 설비 대출 80%일 때 땅 매입은 약 {M.compare(True, 80)['cross']:.0f}년, 임차는 약 {M.compare(False, 80)['cross']:.0f}년에야 앞선다. 대출 없이는 더 늦거나 앞서지 못한다(<a href='#k'>4-1</a>).</li>"
          "<li><b>단가가 승부처다.</b> 130원이면 원리금 상환기에 현금이 마이너스가 되기 시작한다. 정부는 태양광 계약단가를 장기적으로 더 낮추려 한다.</li></ul>")

    # 제도
    h += ("<h2 id=b>1. 돈이 들어오는 구조 — 2027년에 바뀐다</h2>"
          + table(["", "지금까지 (RPS)", "2027년부터 (계약시장)"], [
              ["파는 방식", "전기(SMP) + 인증서(REC)를 현물 또는 고정가격계약", "정부 상한가 안에서 입찰 → 한전과 장기계약"],
              ["계약기간", "고정가격계약 20년", "원칙 20년, 태양광 입찰 연 4회 이내"],
              ["정산", "가중치(땅 100kW 미만 1.2, 지붕 1.5 등)", "SMP 가 계약가보다 낮으면 차액 보전, 높으면 계약가까지만. 가중치 대신 우대가격(점차 축소)"],
              ["소규모", "소형 태양광 우대", "500kW 이하 별도 시장, 여러 설비를 묶는 통합사업자"],
              ["현물시장", "REC 현물 거래", "기존 사업자만 2029년 말까지"]])
          + f"<p class=meta>{ref('etnews', 'idxno=90356')} 고시안은 초안이고 상한가격 금액은 아직 없다. 2026년 12월 행정예고, 2027년 상반기 첫 입찰 예정.</p>"
          + "<section class='card warn'><h3>⏰ 시한: 2026-12-31</h3><p>올해 안에 <b>발전사업 허가</b>를 받고 2027-12-31까지 사용전검사를 마치면 기존 RPS 에 들어갈 수 있다" + ref("idxno=90356")
          + f". 지금 현물가로 계산하면 100kW 땅 설비는 약 <b>{spot_g:.0f}원/kWh</b>(SMP 131 + REC 71×1.2), 지붕은 {spot_r:.0f}원이다" + ref("week3", "ce01RPvrFD4")
          + " (이 값은 제가 조합해 계산한 것). 그러나 현물가는 <b>2029년까지만</b>이고 이후는 전환입찰이므로 20년 수익으로 잡으면 안 된다. 남은 한 달에 쫓겨 계약하면 분양 사기에 가장 취약하다.</p></section>")

    # 정부 보장
    h += ("<h2 id=c>2. 정부가 보조·보장해 주는 것 (핵심 질문)</h2>"
          + table(["항목", "보장·지원 내용", "보장하지 않는 것·조건"], [
              ["20년 장기고정가격계약" + ref("etnews"), "낙찰 단가를 20년 적용, 계약 상대는 한전", "입찰에서 떨어지면 없음. 발전량·매출 총액은 보장 안 함"],
              ["정책 융자" + ref("no=6364"), "설치비의 80% 이내(개인·중소기업). 2026년 1분기 금리 1.75%(변동), 5년 거치 10년 분할", "예산 소진 시 마감. 저탄소 모듈 조건. 금리·상환조건은 이번에 공고 원문 첨부로 확인하지 못함"],
              ["햇빛소득마을" + ref("notice_43", "148962030"), "설치비 85%까지 융자(1.75%), 300~1,000kW", "개인 불가(마을 협동조합), 동의율 70~100%, 자부담 15%. 올해 1·2차 접수 마감"],
              ["영농형 태양광법" + ref("newspim"), "농사를 지으며 장기 운영 가능, 정책자금 근거", "실경작 농업인·주민조합만. 하위법령 미정"],
              ["이격거리 완화" + ref("asiae"), "주거지에서 최대 200m까지만 규제", "허가를 보장하는 것은 아님"],
              ["출력제어 보상", "현재 직접 보상 규정 없음(조사 범위 내)" + ref("202608043213i"), "손실은 사업자 부담"]])
          + "<h3>민자고속도로와 비교하면</h3>"
          + table(["", "옛 민자도로 MRG", "태양광 20년 계약"], [
              ["보장 대상", "<b>수입</b>(통행량이 모자라면 정부가 차액 지원)", "<b>단가</b>만(만든 전기에 대해서만)"],
              ["수요·물량 위험", "상당 부분 정부", "사업자(날씨·출력제어·고장·접속)"],
              ["현재", "2009년 폐지" + ref("148818099"), "2027년부터 시행"]])
          + "<p><b>판단:</b> '정부가 보장하는 투자'로 보면 안 된다. 가장 비슷한 안전장치는 <b>SMP 하락을 메워 주는 20년 차액 정산</b>이다. 과거의 소형태양광 고정가격 매입(한국형 FIT)은 2023년에 끝났다.</p>")

    # 비용·제품
    kwh = 100 * 3.6 * 365
    h += ("<h2 id=d>3. 투자비와 제품</h2><h3>처음에 드는 돈 (100kW, 땅 보유 기준)</h3>"
          + table(["항목", "금액", "비고"], [
              ["설치비(모듈·인버터·구조물·전기공사·인허가)", "1.1억~1.5억", "kW당 110~150만. 2024년 조사값 130만(에너지경제연구원 자료, 검색 요약)"],
              ["계통연계비(한전)", "약 1,000만~1,200만", "거리·전력망에 따라 크게 달라짐"],
              ["원격감시·제어장치", "약 500만(보도)", "2027년 접수분부터 20kW 이상 의무라는 보도 — 확인 필요"],
              ["토지", "매입 또는 임대", "100kW 에 대략 수백~1,000평(방식에 따라 다름). 농지전용 부담금 별도"],
              ["ESS", "선택/계통 부족 지역은 사실상 필요", "금액은 조사하지 못함"]])
          + "<h3>해마다 드는 돈</h3>"
          + table(["항목", "연간", "비고"], [["전기안전관리 대행", "약 180만", "100kW 월 15만 원 안팎"], ["보험(태풍·화재)", "약 60만", "자기부담 설정에 따라 차이" + ref("keim9Fw6NwE")],
              ["통신·모니터링", "약 12만", ""], ["수선·인버터 교체 적립", "약 100만(가정)", "인버터는 약 10년 주기 교체" + ref("4GvYI-phLyE")], ["대출 원리금", "대출 조건에 따라", "아래 계산"],
              ["세금", "부가세·종합소득세·지방소득세", "다른 소득과 합산. 건강보험료 영향은 세무사 확인 필요"]])
          + "<h3>모듈을 무엇으로 하면 얼마가 달라지나 (100kW)</h3>"
          + table(["모듈", "W당 가격", "모듈값", "우대가격(입찰)", "연 추가 매출"], [
              ["중국산(진코·JA 등)", "약 180원", "약 1,800만", "없음으로 가정", "0"],
              ["국산 일반", "200~250원", "2,000만~2,500만", "탄소 2등급이면 7원", f"2등급 시 약 {kwh * 7 / 10000:,.0f}만"],
              ["국산 탄소 1등급(프리미엄)", "약 280원", "약 2,800만", "16원" + ref("202607168833i"), f"약 {kwh * 16 / 10000:,.0f}만"]], right=(1, 2, 4))
          + f"<p>1등급 모듈이 중국산보다 약 1,000만 원 비싸도, 우대가격 16원이 그대로 적용되면 연 {kwh * 16 / 10000:,.0f}만 원이 더 들어와 <b>약 {1000 / (kwh * 16 / 10000):.1f}년</b>에 차액을 회수한다(계산값).</p>"
          "<p class=meta>모듈 가격은 보도 시점이 제각각인 참고치이며(국내 공식 시세를 찾지 못함), 어떤 제품이 실제 1·2등급인지는 인증 목록으로 확인해야 한다. 제조사로는 한화큐셀·HD현대에너지솔루션(국산), 진코·JA·LONGi(중국)가 흔히 거론된다. <b>인버터 가격 자료는 찾지 못했다</b> — 견적에서 제조사, 보증기간(흔히 5년), 국내 AS 를 비교할 것. 효율 좋은 N형(TOPCon) 모듈은 같은 용량에 필요한 면적이 줄어든다.</p>"
          "<h3>설치 방식별</h3>"
          + table(["방식", "kW당 설치비(업체 자료)", "특징"], [["공장·건물 지붕", "90만~130만", "땅값 없음, 이격거리 예외, 우대(가중치 1.5 → 우대가격). 지붕 방수·구조 안전 확인"],
              ["지상(토지·농지)", "110만~140만", "토지 허가·민원·이격거리"], ["영농형", "130만~160만", "농사 병행 의무, 차광 30% 수준, 구조물 비용 높음"], ["수상형", "자료 없음", "대규모 위주"]]))

    # 수익
    rows = [[name, _won(r["rev1"]), _won(r["op1"]), f"{r['yield1']:.1f}%", _yr(r["payback"]), f"{r['irr']:.1f}%", _won(r["profit"]), f"{r['roi']:.0f}%",
             f"{r['rows'][0]['cf'] / 12:,.0f} / {r['rows'][5]['cf'] / 12:,.0f}"] for name, r, _ in sims]
    h += ("<h2 id=e>4. 수익과 ROI</h2><p class=meta>가정: 100kW, 총투자 1억 4,100만 원, 하루 3.6시간(연 13.1만 kWh), 모듈 출력 매년 0.5% 감소(가정), 운영비 연 350만 원(매년 2% 상승), 대출 80%·1.75%·5년 거치 10년 상환, 20년, 잔존가치·철거비·세금 제외. 금액 단위 만원.</p>"
          + table(["단가 시나리오", "1년차 매출", "1년차 영업이익", "단순수익률", "회수기간", "IRR", "20년 순이익*", "ROI*", "월 순현금 1년차/6년차"], rows, right=(1, 2, 3, 4, 5, 6, 7, 8))
          + "<p class=meta>* 20년 순이익 = 영업이익 합 − 총투자 − 대출이자. ROI = 순이익 ÷ 총투자. IRR 은 대출 없는 사업 자체의 수익률.</p>"
          + N.line_chart("대출 80%일 때 해마다 손에 남는 돈 (원리금 상환 후)", [f"{y}년" for y in range(1, 21)],
                         [(name, [round(x["cf"]) for x in r["rows"]]) for name, r, _ in sims], "만원/년", zero=False, every=2,
                         note="6~15년차가 고비다. 월 200만 원 광고는 매출이지 손에 남는 돈이 아니다.")
          + N.line_chart("대출 없이 지었을 때 누적 손익 (0 을 넘는 해가 회수 시점)", [f"{y}년" for y in range(0, 21)],
                         [(name, [round(-r["invest"] + sum(x["op"] for x in r["rows"][:y])) for y in range(0, 21)]) for name, r, _ in sims], "만원", zero=False, every=2))
    h += "<h3>설치 단가 × 판매 단가에 따른 IRR</h3>" + table(["kW당 설치비 \\ 판매 단가", "110원", "130원", "147원", "163원"],
          [[f"{u}만 원"] + [f"{M.simulate(unit=u, price=p)['irr']:.1f}%" for p in (110, 130, 147, 163)] for u in (110, 130, 150, 170)], right=(1, 2, 3, 4))
    var = [("기준 (정책 융자)", {}), ("시중금리 5.8%, 15년 원리금", dict(rate=5.8, grace=0, repay=15)), ("대출 없음", dict(loan=0)), ("땅 임차 연 500만", dict(rent=500)), ("지붕(설치 120만, 연계 300만)", dict(unit=120, grid=300))]
    h += "<h3>조건을 바꾸면 (단가 147원)</h3>" + table(["조건", "IRR(사업)", "자기자본 IRR", "20년 순이익(만)", "월 순현금 1년차", "6년차", "상환기 최저 DSCR"],
          [[n, f"{r['irr']:.1f}%", f"{r['eq_irr']:.1f}%", _won(r["profit"]), f"{r['rows'][0]['cf'] / 12:,.0f}만", f"{r['rows'][5]['cf'] / 12:,.0f}만",
            "-" if r["dscr"] is None else f"{r['dscr']:.2f}"] for n, r in ((n, M.simulate(**kw)) for n, kw in var)], right=(1, 2, 3, 4, 5, 6))
    h += ("<p class=meta>자기자본 IRR 이 높게 보이는 것은 빚(80%)의 지렛대 효과다. 같은 만큼 손실도 커진다. DSCR(연 영업이익 ÷ 그해 원리금)이 1보다 작으면 사업 수입만으로 못 갚는다.</p>"
          "<p><b>대안과 비교:</b> 사업 IRR 8% 안팎은 예금보다 높지만, 20년간 돈이 묶이고 되팔기 어려우며 정책·계통 위험을 진다. 세금까지 빼면 실제 수익률은 더 낮다.</p>")

    h += land_section()

    # 계산기
    fields = [("kw", "용량 kW"), ("unit", "kW당 설치비(만)"), ("grid", "계통연계 등(만)"), ("hours", "하루 발전시간"), ("price", "판매 단가(원/kWh)"), ("om", "연 운영비(만)"),
              ("rent", "연 임차료(만)"), ("loan", "대출 비율 %"), ("rate", "금리 %"), ("grace", "거치(년)"), ("repay", "상환(년)"), ("degr", "연 출력감소 %")]
    h += ("<h2 id=f>5. 직접 계산해 보기</h2><section class=card><div class=calc>"
          + "".join(f"<label>{t}<input type=number step=any id=c-{k} value='{M.BASE[k]}'></label>" for k, t in fields)
          + "</div><div class=kpis id=c-out></div><div class=wide><table id=c-tb></table></div></section>" + CALC_JS.replace("__BASE__", json.dumps(M.BASE)))

    h += "<h2 id=g>6. 시장 추세</h2>" + charts_market()

    # 사례
    h += ("<h2 id=h>7. 사례</h2>"
          + table(["사례", "규모·돈", "배울 점"], [
              ["신안 햇빛연금(전남)" + ref("asiatoday"), "안좌 288MW, 약 5,600억 원. 햇빛연금 누적 223억 원", "주민이 이익을 나눠 갖는 모델. 대규모라 개인 사업 모델은 아님"],
              ["김해 햇빛소득마을 1호" + ref("202611261254001"), "997kW, 14.8억 원, 연 매출 약 2억 원 추산", "고속도로 비탈면 등 싼 국공유지 활용. 매출÷발전량으로 역산하면 약 153원/kWh(계산값)"],
              ["파주시 공공 태양광 직접 PPA", "1.1MW, 기업 7곳에 130원/kWh 30년(보도, 검색 요약)", "RE100 기업에 직접 파는 길. 민간 직접 PPA 는 170~185원 언급도 있으나 블로그 자료라 확인 필요"],
              ["영농형(설명 영상)" + ref("Tflg6WXtzXI"), "100kW 약 1.2억, 월 70~80만 원 예상", "실적이 아니라 업체 추정. 농사 수입이 더해짐"],
              ["햇빛소득마을 조건부 선정" + ref("Bp53lrdcOBg", "sTSV5yJkwUQ"), "86곳 중 77곳 조건부", "선정돼도 전력망이 없으면 착공 불가"],
              ["제주 출력제어(2023)" + ref("WFRwr9AzwXk"), "30여 차례 정지, 2천만 원 피해", "보상 없이 멈출 수 있다"],
              ["분양 사기" + ref("jNukne6tY2o"), "계약금 1,800만~2,000만 원 손실 사례", "허가·접속·지목을 직접 확인하지 않은 것이 원인"]])
          + "<p class=meta><b>해외:</b> 일본은 2027년도부터 대규모 지상형을 FIT/FIP 지원에서 빼는 방안을 검토 중이고, 독일도 2027년부터 신규 설비의 고정 매입가를 없애는 개편을 추진(미확정) 중이라는 보도다(검색 요약). 보장에서 시장 경쟁으로 가는 흐름은 비슷하다.</p>")

    # 유의점
    h += ("<h2 id=i>8. 사업으로 할 때 유의할 점</h2>"
          + table(["위험", "내용", "대비"], [
              ["계통 접속", "접속 대기 3,546MW, 호남 포화. 변전소 신설 평균 6년" + ref("idxno=22345"), "<b>계약 전에</b> 한전 접속 가능 용량을 서면으로 확인"],
              ["인허가", "발전사업허가를 받아도 개발행위허가에서 막힐 수 있음" + ref("solar-power-plant-scam"), "허가 불가 시 계약금 반환 조항"],
              ["가격", "SMP·REC 변동, 입찰 단가 하락 추세", "130원·110원에서도 원리금이 갚아지는지 계산"],
              ["출력제어", "보상 없음, 지역 편차 큼", "지역별 제어 이력 확인, 매출 5~10% 감소 가정도 계산"],
              ["금리", "정책 융자는 변동금리·예산 한도, 시중금리 5%대 후반 언급", "시중금리로도 버티는지 확인"],
              ["자연재해·고장", "태풍·화재·인버터 고장", "보험 보장 한도·자기부담, 보증·AS"],
              ["분양 사기", "'월 ○○만 원 보장', 선입금 요구, 선로 용량 과장", "등기·허가증·접속 서류 직접 확인, 대금은 공정 연동"],
              ["땅과 출구", "20년 묶임, 임대 계약 해지 위약금, 철거·원상복구비", "계약서의 해지·승계·철거 조항"],
              ["농지", "편법 시설은 전수조사 대상이 될 수 있음" + ref("Tflg6WXtzXI"), "영농 의무를 실제로 지킬 수 있는지"],
              ["세금·건보", "다른 소득과 합산 과세", "착수 전에 세무사 상담"]]))
    h += ("<h2 id=j>9. 시작하기 전에 할 일 (순서)</h2><ol><li>후보 부지(지붕)의 <b>지번</b>으로 한전 접속 가능 용량 확인</li><li>토지이음에서 용도지역·지목, 지자체에 개발행위허가 가능 여부 문의</li>"
          "<li>시공사 3곳 이상 견적(모듈·인버터 모델명, 탄소등급, 보증, 계통연계비 포함 여부)</li><li>위 계산기에 견적을 넣고 <b>130원·시중금리</b> 조건에서도 버티는지 확인</li>"
          "<li>2026년 12월 행정예고되는 계약시장 고시(상한가격·우대가격·소규모 기준) 확인 후 결정</li><li>계약서에 불허 시 반환, 공정 연동 지급, 이행보증보험 조항</li></ol>"
          "<h3>이번 조사에서 확인하지 못한 것</h3><ul><li>2027년 상한가격·우대가격 금액, 2026년 4분기 정책융자 금리와 태양광 지원 한도</li><li>인버터 가격, 국산·중국산 모듈의 현재 국내 공식 시세</li><li>후보 지역별 실거래 땅값·임대료(4-1 은 한 지역 자료와 업체 제시가 기준), 농지·산지 전용 부담금, 건강보험료 영향</li></ul>")

    # 참고 자료
    h += ("<h2 id=src>참고 자료</h2><p class=meta>'업체' 자료와 영상은 영업 목적이 섞일 수 있다. 영상 요약은 유튜브 자동 자막을 읽고 정리한 것이라 오인식이 있을 수 있다.</p><ol class=src>"
          + "".join(f"<li id=src{i}><span class=chip>{e(k)}</span> <a href='{e(u)}' target=_blank rel=noopener>{e(t)}</a><div class=meta>{e(s)}</div></li>" for i, (k, t, u, s) in enumerate(SOURCES, 1)) + "</ol>")
    return h


CALC_JS = """<script>(function(){var B=__BASE__;
function sim(p){var invest=p.kw*p.unit+p.grid,loan=invest*p.loan/100,bal=loan,principal=p.repay?loan/p.repay:0,rows=[];
 for(var y=1;y<=p.years;y++){var gen=p.kw*p.hours*365*Math.pow(1-p.degr/100,y-1),rev=gen*p.price/10000,cost=p.om*Math.pow(1+p.om_up/100,y-1)+p.rent,interest=bal*p.rate/100,pay=y>p.grace?Math.min(principal,bal):0;
  if(y===p.grace+p.repay)pay=bal;bal-=pay;rows.push({y:y,rev:rev,op:rev-cost,debt:interest+pay,cf:rev-cost-interest-pay,interest:interest})}
 var flows=[-invest].concat(rows.map(function(r){return r.op}));
 function npv(r){return flows.reduce(function(s,f,i){return s+f/Math.pow(1+r,i)},0)}
 var lo=-0.99,hi=1,irr=null;if(npv(lo)*npv(hi)<=0){for(var i=0;i<100;i++){var m=(lo+hi)/2;if(npv(lo)*npv(m)<=0)hi=m;else lo=m}irr=m*100}
 var acc=-invest,payback=null;for(var j=0;j<rows.length;j++){var f=rows[j].op;if(acc+f>=0&&f>0){payback=j+(-acc)/f;break}acc+=f}
 var sum=function(k){return rows.reduce(function(s,r){return s+r[k]},0)},profit=sum('op')-invest-sum('interest');
 return {invest:invest,rows:rows,irr:irr,payback:payback,profit:profit,roi:invest?profit/invest*100:0}}
function n(v){return Math.round(v).toLocaleString('ko-KR')}
function run(){var p={},k;for(k in B){var el=document.getElementById('c-'+k),v=el?parseFloat(el.value):NaN;p[k]=isFinite(v)&&v>=0?v:B[k]}p.loan=Math.min(p.loan,100);p.grace=Math.round(p.grace);p.repay=Math.round(p.repay);
 var r=sim(p),out=document.getElementById('c-out'),tb=document.getElementById('c-tb');
 out.textContent='';[['총투자',n(r.invest)+'만'],['1년차 매출',n(r.rows[0].rev)+'만'],['사업 IRR(20년)',r.irr==null?'-':r.irr.toFixed(1)+'%'],['회수기간',r.payback==null?'20년 내 불가':r.payback.toFixed(1)+'년'],['20년 순이익',n(r.profit)+'만'],['ROI',r.roi.toFixed(0)+'%']].forEach(function(x){
  var d=document.createElement('div');d.className='kpi';var s=document.createElement('small');s.textContent=x[0];var b=document.createElement('b');b.textContent=x[1];d.appendChild(s);d.appendChild(b);out.appendChild(d)});
 tb.textContent='';function row(c,tag){var tr=document.createElement('tr');c.forEach(function(t,i){var td=document.createElement(tag||'td');td.textContent=t;td.className='r';tr.appendChild(td)});tb.appendChild(tr)}
 row(['연차','매출(만)','영업이익','원리금','남는 돈/년','남는 돈/월'],'th');r.rows.forEach(function(x){if([1,2,5,6,10,15,16,20].indexOf(x.y)>=0)row([x.y+'년',n(x.rev),n(x.op),n(x.debt),n(x.cf),n(x.cf/12)])})}
[].forEach.call(document.querySelectorAll('.calc input'),function(i){i.oninput=run});run();window.__solarSim=sim})();</script>"""
