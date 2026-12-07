# 실험 결과

자동 지표는 실행 기록에서 계산하고, 사람 평가 지표는 `scoring.csv`에 적은 값을 평균 내요.

| 세트 | 버전 | 실행 | 분위기 라벨 | 일관성 | 형식 오류 | 검증 지적(1차) | 입력 토큰 | 출처 없는 주장 | 사실 오류 | 재현율 | 유용성 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| A_jobs_report | v1 | 3 | ?, ?, ? | 라벨 없음 | 0 | - | 5332 | 0.0 | 0.0 | 100% | - |
| A_jobs_report | v2 | 3 | 다소 비관, 다소 비관, 다소 비관 | 3/3 | 0 | - | 5668 | 0.7 | 0.3 | 100% | - |
| A_jobs_report | v3 | 3 (실패 1) | ?, 다소 비관, 다소 비관 | 2/3 | 2 | - | 16203 | 0.0 | 0.5 | 92% | - |
| A_jobs_report | v4 | 3 | 다소 비관, 다소 비관, 다소 비관 | 3/3 | 0 | - | 24309 | 0.0 | 0.3 | 83% | - |
| A_jobs_report | v5 | 3 | 다소 비관, 다소 비관, 다소 비관 | 3/3 | 1 | 0.3 | 38305 | 0.0 | 0.0 | 83% | - |
| B_weekday | v1 | 3 | 낙관, ?, ? | 1/3 | 0 | - | 4209 | 0.0 | 0.0 | 100% | - |
| B_weekday | v2 | 3 | 다소 낙관, 중립, 중립 | 2/3 | 0 | - | 4546 | 0.7 | 0.0 | 86% | - |
| B_weekday | v3 | 3 | 다소 낙관, 다소 낙관, 다소 낙관 | 3/3 | 0 | - | 15706 | 0.3 | 0.3 | 81% | - |
| B_weekday | v4 | 3 | 중립, 중립, 중립 | 3/3 | 0 | - | 18966 | 0.3 | 0.3 | 86% | - |
| B_weekday | v5 | 3 (실패 2) | 중립, 중립, 중립 | 3/3 | 0 | 1.0 | 32550 | 0.3 | 0.3 | 86% | - |
| C_weekend | v1 | 3 | 낙관, ?, ? | 1/3 | 0 | - | 2246 | 0.0 | 0.0 | 100% | - |
| C_weekend | v2 | 3 | 중립, 중립, 중립 | 3/3 | 0 | - | 2584 | 0.0 | 0.0 | 100% | - |
| C_weekend | v3 | 3 | 중립, 다소 비관, 중립 | 2/3 | 0 | - | 9835 | 0.3 | 0.0 | 100% | - |
| C_weekend | v4 | 3 | 중립, 중립, 중립 | 3/3 | 1 | - | 14490 | 0.0 | 0.0 | 100% | - |
| C_weekend | v5 | 3 | 중립, 중립, 중립 | 3/3 | 0 | 0.0 | 17670 | 0.0 | 0.0 | 100% | - |

## 결과 파일

- A_jobs_report / v1: [run1](results/A_jobs_report/v1/run1.md), [run2](results/A_jobs_report/v1/run2.md), [run3](results/A_jobs_report/v1/run3.md)
- A_jobs_report / v2: [run1](results/A_jobs_report/v2/run1.md), [run2](results/A_jobs_report/v2/run2.md), [run3](results/A_jobs_report/v2/run3.md)
- A_jobs_report / v3: [run1](results/A_jobs_report/v3/run1.md), [run2](results/A_jobs_report/v3/run2.md), [run3](results/A_jobs_report/v3/run3.md)
- A_jobs_report / v4: [run1](results/A_jobs_report/v4/run1.md), [run2](results/A_jobs_report/v4/run2.md), [run3](results/A_jobs_report/v4/run3.md)
- A_jobs_report / v5: [run1](results/A_jobs_report/v5/run1.md), [run2](results/A_jobs_report/v5/run2.md), [run3](results/A_jobs_report/v5/run3.md)
- B_weekday / v1: [run1](results/B_weekday/v1/run1.md), [run2](results/B_weekday/v1/run2.md), [run3](results/B_weekday/v1/run3.md)
- B_weekday / v2: [run1](results/B_weekday/v2/run1.md), [run2](results/B_weekday/v2/run2.md), [run3](results/B_weekday/v2/run3.md)
- B_weekday / v3: [run1](results/B_weekday/v3/run1.md), [run2](results/B_weekday/v3/run2.md), [run3](results/B_weekday/v3/run3.md)
- B_weekday / v4: [run1](results/B_weekday/v4/run1.md), [run2](results/B_weekday/v4/run2.md), [run3](results/B_weekday/v4/run3.md)
- B_weekday / v5: [run1](results/B_weekday/v5/run1.md), [run2](results/B_weekday/v5/run2.md), [run3](results/B_weekday/v5/run3.md)
- C_weekend / v1: [run1](results/C_weekend/v1/run1.md), [run2](results/C_weekend/v1/run2.md), [run3](results/C_weekend/v1/run3.md)
- C_weekend / v2: [run1](results/C_weekend/v2/run1.md), [run2](results/C_weekend/v2/run2.md), [run3](results/C_weekend/v2/run3.md)
- C_weekend / v3: [run1](results/C_weekend/v3/run1.md), [run2](results/C_weekend/v3/run2.md), [run3](results/C_weekend/v3/run3.md)
- C_weekend / v4: [run1](results/C_weekend/v4/run1.md), [run2](results/C_weekend/v4/run2.md), [run3](results/C_weekend/v4/run3.md)
- C_weekend / v5: [run1](results/C_weekend/v5/run1.md), [run2](results/C_weekend/v5/run2.md), [run3](results/C_weekend/v5/run3.md)

## 지표 설명

- **일관성**: 같은 입력으로 여러 번 돌렸을 때 가장 많이 나온 분위기 라벨의 비율 (v1은 정해진 라벨 없이 자유롭게 써서 라벨을 못 찾으면 ?로 표시하고 일관성에 넣지 않아요)
- **형식 오류**: JSON 형식이 틀려 다시 시킨 횟수 (단일 프롬프트 버전은 형식을 검사하지 않아요)
- **검증 지적(1차)**: 자체 검증(v5)이 첫 초안에서 찾은 문제 수의 평균
- **입력 토큰**: 실행 한 번에 Claude에 넣은 토큰 수의 평균 (구독 사용량의 기준)
- **출처 없는 주장, 사실 오류, 재현율, 유용성**: 사람이 `scoring.csv`에 적어요. 재현율 = 맞힌 이슈 수 / 정답 이슈 수
