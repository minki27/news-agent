# 시연: 세트별 단계 출력

최종 체인(v5)이 같은 기사 묶음을 다섯 단계에 걸쳐 어떻게 바꾸는지 보여줘요. 프롬프트 전문은 [../prompts.md](../prompts.md), 단계 설명은 [../../WORKFLOW.md](../../WORKFLOW.md)에 있어요.

웹사이트 화면: [홈](screens/1_home.png), [브리핑 자세히 보기](screens/2_detail_jobs_report.png), [휴대폰 홈](screens/3_mobile_home.png), [휴대폰 자세히 보기](screens/4_mobile_detail.png), [다크 모드](screens/1_home_dark.png)

## 세트 A: 12월 4일 고용보고서 발표 전후 (큰 이슈)

출처: `demo/trace_A_jobs_report.json` (단계마다 입력·출력 전체 기록) · Claude 호출 5번 · 입력 토큰 31,236

### [1] 관련성 분류: 기사 38건 중 29건 남김

| 뺀 기사 | 이유 |
|---|---|
| Housing costs aren’t just a Gen Z problem — their parents also pay a price when young adults buy homes | 개인 주거비 부담 중심의 생활 기사 |
| The U.S. proposed the first definition of ultraprocessed foods. And it puts most whole-grain breads in the same category as soda. | 식품 건강 정책으로 경제 흐름과 무관 |
| How Trump and Kennedy Have Overruled F.D.A. Scientists on Product Safety | FDA 제품 안전 정치 기사로 경제와 무관 |
| ‘We have $4,000 a month in interest we don’t even touch’: I’m 66 and financially secure. Why is it so hard to spend money? | 개인 재테크·소비 상담 |
| We have $4 million in a traditional 401(k) after 50 years of marriage. Do we face astronomical taxes? | 개인 재테크·세금 상담 |
| You’re About to Make Your Last Mortgage Payment. Now What? | 개인 재테크 팁 |
| Read this before giving an AI agent access to your bank account. You’ll be on the hook if it misuses your money. | 개인 금융 소비자 조언 |
| How I’m saving $1,300 on my health insurance next year | 개인 재테크 팁 (건강보험 절약) |
| How confidence hurts you (in sports betting) | 스포츠 베팅 관련 비경제 기사 |

### [2] 이슈 묶기·중요도: 이슈 15개

| 중요도 | 방향 | 이슈 | 기사 수 |
|---|---|---|---|
| 5 | 부정 | 11월 고용 6천 명 감소, 실업률 하락 | 5 |
| 5 | 부정 | 연준 금리 인상 전망과 증시 영향 | 2 |
| 5 | 부정 | OpenAI 재무 우려에 AI주 하락 | 4 |
| 4 | 부정 | 엔비디아 중국 반입 스캔들과 의회 압박 | 4 |
| 3 | 혼재 | OECD, 성장률 상향하나 AI 매도 경고 | 1 |
| 3 | 부정 | 정부 셧다운 우려, 연휴 여행 차질 | 1 |
| 3 | 부정 | 프리덤홀딩 SEC 사기 혐의로 폭락 | 1 |
| 2 | 혼재 | AI와 일자리, 고용 영향 논쟁 | 2 |
| 2 | 혼재 | 마이크론·키옥시아 등 메모리 반도체주 | 2 |
| 2 | 혼재 | 증시 밸류에이션과 반등 신호 분석 | 2 |
| 2 | 긍정 | 헬스케어·소형주 유망 종목 추천 | 1 |
| 2 | 긍정 | 2027년 주택 가격·모기지 금리 전망 | 1 |
| 2 | 중립 | 라가르드, 다보스포럼 수장으로 선임 | 1 |
| 1 | 중립 | S&P 500 편입 후보 기업 거론 | 1 |
| 1 | 중립 | 연준, 퍼스트 뱅코프 인수 신청 승인 | 1 |

### [3] 분위기 판단 (CoT): **다소 비관** (확신 medium)

- 긍정 근거 4개, 부정 근거 7개
- 무게 비교: 긍정 근거는 헬스케어 종목 추천과 2027년 주택 전망 정도로 모두 중요도 2의 약한 기사다. 반면 중요도 5의 부정 이슈가 셋(고용 감소, 연준 금리 인상 전망, AI주 하락)이고 중요도 4의 엔비디아 스캔들도 있으며, 중요도 3의 부정 이슈도 셋이다. 부정 쪽이 확실히 더 무겁다. 다만 실업률이 하락했고 OECD가 성장률을 올렸으며 i8~i10은 방향이 엇갈려, 부정 이슈가 여럿이고 긍정이 거의 없는 '비관' 수준까지는 아니라고 보고 '다소 비관'으로 판단한다. 부정 이슈가 AI·기술주와 연준 금리 경로에 집중되어 있어 시장 심리 위축이 주된 위험이다.

### [4] 한국어 브리핑

> **고용은 6천 명 줄고 연준은 금리 인상을 앞두고 있어, AI주 부진과 함께 시장 분위기가 무거워요**

- 11월 비농업 신규 고용이 6천 명 줄었고, 연준(Federal Reserve)은 부진한 고용에도 인플레이션에 집중하고 있어요.
- OpenAI 재무 우려와 엔비디아(Nvidia) 관련 악재가 겹치면서 엔비디아, 오라클(Oracle) 등 AI주가 하락했어요.
- OECD가 성장률 전망은 올렸지만 AI 관련 매도가 성장을 해칠 수 있다고 경고해 낙관하기는 어려워요.

주요 이슈: 11월 고용 6천 명 감소, 실업률 하락 / 연준 금리 인상 전망과 증시 영향 / OpenAI 재무 우려에 AI주 하락 / 엔비디아 중국 반입 스캔들과 의회 압박 / OECD, 성장률 상향하나 AI 매도 경고

### [5] 자체 검증

- 1차 검증: 통과

## 세트 B: 12월 1일 평범한 평일

출처: `results/B_weekday/v5/run1.json` (실험 실행 기록) · Claude 호출 5번 · 입력 토큰 25,313

### [1] 관련성 분류: 기사 26건 중 16건 남김

뺀 기사:

- Warren Buffett Wanted Most People Investing in Index Funds
- My wealthy brother and I split a $6,000 bill 50/50 for our parents’ Christmas flights and hotel. Is that fair?
- I used air miles to purchase flights for my partner and me. He insists that’s free money. Who’s right?
- ‘It was 8 years of torture’: My sister emptied my parents’ $1.8 million estate. She did it so easily.
- All I want for Christmas is cash. How can I ask for money without sounding greedy?
- Puck Buys Tina Brown’s Fresh Hell Newsletter
- Robert F. Kennedy Jr. Names Dr. Sara Brenner as Acting F.D.A. Commissioner
- Senate Republicans Advance Trump Ally for Federal Watchdog Role at G.A.O.
- Former RFK Jr. advisor Sara Brenner tapped as acting FDA commissioner
- Colorado Starts an Effort to Provide Health Care Cost Transparency

### [2] 이슈 묶기·중요도: 이슈 14개

| 중요도 | 방향 | 이슈 | 기사 수 |
|---|---|---|---|
| 4 | 긍정 | 10월 구인 건수 2년 만에 최고 | 1 |
| 4 | 혼재 | 국채금리·유가 동반 급등 | 1 |
| 4 | 부정 | 엔비디아 제한 칩 중국 유입 논란 | 2 |
| 4 | 중립 | 워런 버핏 별세 | 1 |
| 4 | 부정 | 포드 독일 완성차 생산 중단 | 2 |
| 3 | 부정 | 이민 단속으로 GDP 성장률 0.2%p 하락 | 1 |
| 3 | 긍정 | 블랙프라이데이 소비 호조 지속 | 1 |
| 3 | 긍정 | 네오클라우드 AI 인프라주 급등 | 1 |
| 3 | 부정 | 올스테이트·푸르덴셜 장기 시스템 장애 | 1 |
| 3 | 긍정 | 연준, 페드나우 중개기관 이용 규정 확정 | 1 |
| 3 | 부정 | 항공관제 장애로 전국 운항 중단 | 1 |
| 2 | 중립 | 트럼프 계좌 900억 달러 아닌 90억 달러 적립 | 1 |
| 2 | 중립 | AI의 암호 해독 이론적 진전 | 1 |
| 1 | 중립 | 베센트 재무장관 인물 프로필 | 1 |

### [3] 분위기 판단 (CoT): **중립** (확신 low)

- 긍정 근거 4개, 부정 근거 6개
- 무게 비교: 긍정 쪽에서는 중요도 4의 구인 건수 호조(i1)가 가장 무겁고, 소비 호조(i7)와 AI 인프라주 강세(i8)가 뒷받침한다. 부정 쪽에는 중요도 4 이슈 두 건(i3, i5)과 중요도 3 이슈 세 건(i6, i9, i11)이 있어 개수는 더 많다. 다만 i3와 i5는 각각 정책 논란과 해외(독일) 생산 구조조정이라 미국 경제 전반에 미치는 직접 충격이 제한적이다. i9, i11은 일회성 장애 성격이 강하고, i6는 중장기 요인이다. 반면 긍정 이슈는 고용과 소비라는 경기의 핵심 지표를 직접 보여준다. i2는 방향이 엇갈리고 i4(버핏 별세)는 중립이라 판단에서 제외했다. 전체적으로 양쪽이 비슷하게 맞서 뚜렷한 방향성이 없어 중립으로 본다.

### [4] 한국어 브리핑

> **구인 건수는 2년 만에 최고지만, 국채 금리·유가 급등과 엔비디아 칩 논란이 겹쳤어요**

- 10월 구인 건수가 774만 건으로 2년 넘게 만에 가장 많아서 노동시장 수요가 강해 보여요.
- 블랙프라이데이부터 사이버먼데이까지 소비가 물가 부담 속에서도 높은 수준을 이어갔어요.
- 엔비디아 제한 칩 논란, 포드의 독일 생산 중단, 이민 단속의 성장 부담 같은 악재도 함께 있어서 전체 분위기는 중립이에요.

주요 이슈: 10월 구인 건수 2년 만에 최고 / 국채 금리·유가 동반 급등 / 엔비디아 제한 칩 중국 유입 논란 / 포드 독일 완성차 생산 중단 / 워런 버핏 별세

### [5] 자체 검증

- 1차 검증: 통과

## 세트 C: 추수감사절 연휴 주말 (조용한 시간)

출처: `results/C_weekend/v5/run1.json` (실험 실행 기록) · Claude 호출 5번 · 입력 토큰 17,709

### [1] 관련성 분류: 기사 11건 중 7건 남김

뺀 기사:

- Thriftmas: Holiday shoppers are choosing second-hand stores to save money this year
- Cars Keep Getting Bigger. The ‘Carspreading’ Campaign Wants to Change That.
- It’s Boom Times for Old TV Shows. New TV, Not So Much.
- NBC Pulls an Ad That Some Described as Antisemitic

### [2] 이슈 묶기·중요도: 이슈 7개

| 중요도 | 방향 | 이슈 | 기사 수 |
|---|---|---|---|
| 4 | 혼재 | 최근 증시 변동성 확대와 향후 전망 | 1 |
| 4 | 부정 | United Fidelity 은행 폐쇄, 올해 7번째 | 1 |
| 3 | 긍정 | 블랙프라이데이 매출 5.8% 증가 | 1 |
| 3 | 중립 | 미 정부의 민간 기업 지분 인수 확대 | 1 |
| 3 | 긍정 | AI 기업 몰리며 맨해튼 사무실 호황 | 1 |
| 2 | 중립 | 사우디, 비전 2030 지출 방식 전환 | 1 |
| 2 | 중립 | 넷플릭스 게임 전략 4개 분야로 압축 | 1 |

### [3] 분위기 판단 (CoT): **중립** (확신 low)

- 긍정 근거 2개, 부정 근거 2개
- 무게 비교: 긍정 쪽은 소비(i3)와 AI 관련 부동산 수요(i5)로 중요도 3짜리 이슈 두 건이고, 부정 쪽은 중요도 4의 은행 폐쇄(i2)와 방향이 엇갈리는 증시 변동성(i1)이다. 은행 폐쇄는 무게가 있지만 단일 사건이며 시스템 전반의 위기로 이어진다는 근거는 입력에 없다. 증시 변동성은 방향이 mixed라 한쪽으로 단정하기 어렵다. 정부의 지분 인수(i4), 사우디(i6), 넷플릭스(i7)는 중립이라 판단에 영향이 작다. 전체적으로 긍정과 부정이 비슷한 무게여서 중립이 적절하다.

### [4] 한국어 브리핑

> **소비와 AI 투자는 탄탄하지만, 은행 폐쇄와 증시 출렁임은 부담이에요**

- 블랙프라이데이 매출이 5.8% 늘어, 빠듯한 예산 속에서도 소비가 이어지고 있어요.
- AI 기업 수요로 맨해튼 사무실 시장이 2000년 이후 가장 좋은 해를 향하고 있어요.
- 올해 7번째 은행 폐쇄와 최근 증시 변동성이 불확실성을 키우고 있어요.

주요 이슈: United Fidelity 은행 폐쇄, 올해 7번째 / 최근 증시 변동성 확대와 향후 전망 / 블랙프라이데이 매출 5.8% 증가 / AI 기업 몰리며 맨해튼 사무실 호황 / 미 정부의 민간 기업 지분 인수 확대

### [5] 자체 검증

- 1차 검증: 통과
