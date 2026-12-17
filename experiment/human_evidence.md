# 사람 대상 신경·정신건강 근거 재평가

2026-12-15 · [임상시험](clinical_trials.md) · [뇌와 혈액 전사체](brain_context.md) · [조사 추정값](tables/survey_estimates.csv) · [교안 적용표](course_methods.md)

## 연구 결론

PBO와 피레트린류는 제품 사례로 유지한다. 동일 제품군에서 사람의 신경·정신건강 상승작용을 판정할 직접 비교가 없다. 임상시험은 제품과 가깝지만 평가 항목이 다르고, 아래 인구조사는 관심 증상을 실제 측정했지만 노출 물질이 다르다. 두 자료를 연결해 한 연구에서 관찰한 것처럼 서술할 수 없다.

| 근거 단위 | 사람에게서 확인한 내용 | 결론의 경계 |
|---|---|---|
| ClinicalTrials.gov 및 DailyMed | 머릿니 치료 연구 3건. [NCT03617926](https://clinicaltrials.gov/study/NCT03617926)의 RID군 35명에서 국소 이상감각은 관찰 시점별 0건 | 현재 라벨로 과거 제형을 확정할 수 없다. 반복 시점을 합쳐 210명으로 세지 않는다. 중추신경·정신과 전용 종말점이 없다. |
| [산전 노출 코호트](https://pubmed.ncbi.nlm.nih.gov/21300677/) | 높은 PBO 노출군에서 보정 후 생후 36개월 정신발달지수가 평균 3.9점 낮았다. 퍼메트린과 점수의 연관은 관찰되지 않았다. | PBO 단일 지표의 관찰 연관이다. 퍼메트린과 천연 피레트린류는 구별한다. |
| GEO | 선택 물질의 CTD 단독 유전자와 조현병 해마 8개, 양극성장애 전전두피질 0개, 주요우울장애 전혈 4개가 겹쳤다. | 노출 정보가 없다. 기존의 제한 기준 정신질환 연결까지 만족한 행은 0건이다. 혈액을 뇌로 바꾸어 해석하지 않는다. |
| CDC NHANES | 소변 3-PBA와 우울 증상·인지검사 점수를 같은 사람에서 연결했다. | 합성 피레스로이드 계열의 별도 탐색이다. 3-PBA로 PBO나 피레트린류 노출을 특정할 수 없다. |

## 성인 인구조사 재분석

![NHANES 성인 관찰 자료](figures/human_survey.png)

[CDC 농약 대사체](https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2013/DataFiles/UPHOPM_H.htm), [설문](https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2013/DataFiles/DPQ_H.htm), [인지검사](https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2013/DataFiles/CFQ_H.htm), [크레아티닌](https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2013/DataFiles/ALB_CR_H.htm), [인구학](https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2013/DataFiles/DEMO_H.htm) 자료를 사용했다. 한 주기에서 세 지표가 동시에 제공되는 2013–14년을 선택했다.

| 검사 | 연령 해당 → 점수 있음 → 보정 분석 | 소변 3-PBA 두 배당 점수 차이 (95% CI) | 검출값만 남긴 보정치 |
|---|---|---|---|
| PHQ-9 | 1,867 → 1,711 → 1,661 | +0.174 (0.037, 0.311) | +0.221 |
| 숫자기호 치환 | 582 → 522 → 504 | +0.754 (−0.130, 1.638) | +0.912 |
| 동물 이름 유창성 | 582 → 545 → 523 | +0.108 (−0.220, 0.436) | −0.005 |

PHQ-9은 높은 점수가 더 많은 증상을 뜻한다. 0–27점 척도에서 작은 양의 연관이었으며 세 보정 결과에 Bonferroni를 적용한 동시 구간은 +0.0013~+0.3473으로 하한이 0에 매우 가깝다. 우울증 진단이나 임상적 중요성을 판정하지 않는다. 높은 점수가 더 좋은 수행을 뜻하는 두 인지검사는 모두 구간이 0을 포함했다. 인지 저하를 뒷받침하지 않으며 무영향을 확정하지도 않는다.

- SEQN 일대일 연결 후 18세 이상 1,956명을 보존했다. 교육 변수 때문에 PHQ-9은 20세 이상, 인지검사는 60세 이상이다. DPQ010~090이 모두 0–3일 때만 합산하고 인지검사는 해당 연습 통과와 점수 보유를 요구했다. 분석 표본은 서로 겹친다.
- URXOPM(µg/L)을 log2 변환했다. 검출한계 0.10 미만은 CDC 제공 대체값을 유지하고 URDOPMLC=0만 사용한 보정 모형을 추가했다. 유효한 교육코드 1–5와 양수 크레아티닌·대사체·가중치를 요구했다. 미보정과 보정 모형의 분석자는 동일하다.
- WTSC2YR 가중 선형회귀에 연령, 성별, 교육 범주, log2 소변 크레아티닌을 넣었다. [CDC 분산추정 원칙](https://wwwn.cdc.gov/nchs/nhanes/tutorials/varianceestimation.aspx)에 따라 15개 층과 30개 PSU에서 선형화 영향함수 합계의 층내 분산을 계산하고 자유도 15의 t 구간을 적용했다. 3개 주 분석의 동시 구간 외 민감도 결과는 탐색용이다.
- 단면조사, 한 번의 소변 검사, 완전사례 선택, 식습관·소득·동반질환 등 미보정 교란, 노출과 증상의 시간 순서 불명확성이 남는다. 직접 신경독성의 입증이나 개인별 위험 추정은 불가능하다.

## 분자 수준의 교차 확인

CTD 제한 기준 두 질환에 연결된 유전자 6개를 Entrez와 기호로 맞추고 UniProtKB reviewed의 GeneID와 taxon 9606을 재확인했다. [단백질 표](../data/human/human_proteins.csv)와 [경로별 교집합](tables/human_pathway_context.csv)에 근거를 남겼다.

| 질환 분류 | KEGG 양측 공통 / 합집합 | Reactome 양측 공통 / 합집합 | 예시 |
|---|---|---|---|
| 자폐스펙트럼장애 | 6/14 | 1/12 | [hsa00980](https://www.kegg.jp/pathway/hsa00980), [R-HSA-211981](https://reactome.org/content/detail/R-HSA-211981) |
| 조현병 | 22/128 | 3/55 | [hsa04010](https://www.kegg.jp/pathway/hsa04010), [R-HSA-5620971](https://reactome.org/content/detail/R-HSA-5620971) |

ingredients=2는 양쪽 물질에서 출발한 유전자가 같은 경로에 속한다는 뜻이다. KEGG의 AKT1 하나가 104개 경로에 등장하므로 단순 공통 수는 질환 위험 순위가 아니다. Reactome 경로 소속으로 특정 반응의 활성화·억제를 판단하지 않았다.

[STRING 12.5](../data/human/human_string.csv)에서 사람 단백질 6개만 입력하고 추가 노드 없이 0.700 이상 연결 5개를 확인했다. 모두 실험 채널 점수가 0이다. IL1B–AKT1은 총점과 문헌 채널이 모두 0.865다. 문헌·DB 중복을 별도의 직접 결합 관찰로 세지 않는다.

[ClinPGx](../data/human/clinpgx_lookup.csv) chemical 이름 검색에서 piperonyl butoxide, pyrethrins, pyrethrin, Pyrethrum은 명칭 일치 항목이 없었다. 대조 검색에서 permethrin과 warfarin은 각각 PA164743137, PA451906이 나왔다. 이 결과는 해당 검색 범위에 한정된다. 다른 약물의 변이 효과를 이 제품 사용자에게 이전하지 않는다.

## 자료와 재실행

[조회 URL·해시](../data/human/human_sources.csv)와 각 CSV에 2026-12-15 조회 시점, UniProt 2026_04, KEGG 갱신일 2026-12-10, Reactome 98을 기록했다. 온라인 재수집은 requests가 있는 환경에서 ../skill/scripts/collection/fetch_human.py --out 새폴더 및 ../skill/scripts/collection/fetch_context.py 새폴더로 분리한다. 임상시험은 human_trials.csv에 원문과 판독을 남겼다. 고정본 재분석은 기말고사 루트에서 python skill/scripts/analysis/analyze_data_links.py 한 번으로 수행한다.
