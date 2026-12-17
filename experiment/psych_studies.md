# 인간 pyrethroid 노출과 정신·행동 결과: 역학 근거 보완

## 목적과 검색 범위

- 대상: 사람 대상 동료심사 역학연구. 동물·세포 기전, 블로그, 독성 최적화 자료는 제외했다.
- 노출: 소변 pyrethroid 대사체(3-PBA, DCCA, DBCA 등)를 우선하고, 정신건강 근거가 드문 성인 연구에서는 농약사용등록부 기반 주변노출을 보조로 포함했다.
- 결과: 우울, 불안, ADHD/주의·과잉행동, ASD 및 CBCL/SDQ 행동척도.
- 검색일: **2026-12-15**. PubMed에서 `pyrethroid 3-PBA depression NHANES`, `pyrethroid ADHD children biomarker`, `prenatal pyrethroid behavior cohort`, `pyrethroid anxiety depression epidemiology`, `pyrethroid autism biomarker`를 검색하고 원 논문의 PubMed 초록을 대조했다.
- 원자료: [`../data/human/psych_studies.csv`](../data/human/psych_studies.csv). 효과값은 논문 초록에 명시된 조정 추정치를 전사했으며, 초록에 개별 추정치가 없으면 임의 계산하지 않았다.

## 근거 등급(이 프로젝트 내부 기준)

| 등급 | 적용 기준 |
|---|---|
| A | 전향적 시간선후, 개인 바이오마커, 충분한 표본 또는 반복 노출/결과 측정 |
| B | 개인 바이오마커가 있으나 단면·소표본·단회 측정 등의 제약 |
| C | 주소 기반 주변노출 또는 직업군처럼 개인 흡수량의 오분류 가능성이 큼 |

`+/-`는 같은 등급 안의 상대적 강약일 뿐, GRADE나 인과판정이 아니다. 관찰연구이므로 A도 인과성을 확정하지 않는다.

## 핵심 결과

1. **성인 우울·불안:** NHANES 2007-2014에서 3-PBA 최고 3분위의 우울증상 오즈가 최저 3분위보다 높았다(OR 1.28, 95% CI 1.00-1.63). 그러나 2026년 혼합물 논문은 거의 같은 NHANES 주기를 다시 쓴 것이므로 독립 복제로 세면 안 된다. 캘리포니아 PEG에서는 의사진단 우울·불안과는 양의 연관이었지만 현재 GDS 우울 기준은 무연관(aOR 1.04, 0.77-1.42)이었다. ESPINA 반복조사는 청소년기 pyrethroid 합계와 우울점수(β 0.69, 0.11-1.27), trans-DCCA와 불안(OR 2.52, 1.52-4.16)을 보고해 시간축 근거를 보완한다.
2. **ADHD:** 한국 반복측정 코호트, Odense 출생코호트, NHANES 2001-2002 분석은 대체로 위험 증가 방향이다. 다만 NHANES 1999-2002의 부모보고 ADHD 분석은 OR 1.16(0.85-1.58)로 무연관이며, 동일 2001-2002 참여자가 다른 NHANES 논문과 겹친다. 따라서 미국 단면연구 두 편을 독립적인 두 번의 재현으로 취급하지 않는다.
3. **행동·정서:** VHEMBE에서 임신 중 3-PBA 10배 증가와 2세 외현화 문제가 연관(RR 1.35, 1.03-1.78)되었다. PELAGIE는 아동 3-PBA와 사회행동이 비단조적으로 연관됐고, trans-DCCA는 외현화 감소 방향도 보여 물질·시기별 결과가 일관되지 않는다. Mount Sinai 연구는 낮은 검출률(<30%)과 n=162 때문에 양성 결과를 탐색적 근거로 둔다.
4. **ASD 및 큰 반례:** MARBLES의 2분기 3-PBA-ASD 추정치는 RRR 1.50이나 CI 0.89-2.51, P=0.12로 불명확하다. 대규모 ECHO 다기관 연구의 비지속성 EDC 혼합물은 ADHD 증상과 연관되지 않았다. ECHO는 pyrethroid 단독 추정치를 제시하지 않아 특정 대사체의 반증은 아니지만, 혼합물 수준의 중요한 반례다.

## 코호트 중복과 해석 규칙

- `NHANES_2001_2002_CHILD_ADHD`: Wagner-Schuman 2015와 Quirós-Alcalá 2014가 부분 중복한다. 결과 정의(DISC/기진단 대 부모보고)와 분석표본이 달라 방향이 달라질 수 있다.
- `NHANES_2007_2014_DEPRESSION`: Wang 2022와 Xu 2026은 같은 조사주기 성인을 재분석한다. 후자는 혼합물·성별 분석의 확장이지 외부 재현이 아니다.
- 동일 코호트 안의 여러 결과·노출창은 한 연구군으로 묶어야 한다. 메타분석 시 가장 사전명시가 명확한 추정치 하나를 선택하거나 상관을 반영한 다변량 방법이 필요하다.
- 단회 소변은 반감기가 짧은 pyrethroid의 장기 평균 노출을 불완전하게 나타낸다. 결과가 양성이든 음성이든 비차등 오분류 가능성을 함께 적는다.

## 개인차와 반례를 반영한 결론

- 성별 차이는 일관되지 않는다. NHANES ADHD에서는 남아에서 강한 신호가 있었지만 한국 반복측정 연구와 Odense에서는 명확한 성별 수정이 없었고, VHEMBE 일부 연관은 여아에서 더 강했다. 성별을 보편적 취약성 순위로 단정하지 않는다.
- 연령·노출창별로 태아기, 2세, 4-6세의 신호가 달랐다. 이는 취약창 가능성을 시사하지만 다중비교와 시점별 노출 변동도 설명이 될 수 있다.
- 정신질환 진단, 증상척도, 부모보고 행동점수는 서로 다른 결과다. 동일한 “정신질환”으로 합산하지 않는다.
- 현재 근거는 **3-PBA 또는 일부 DCCA 계열에 대한 우선 검토 근거**는 제공하지만, 특정 pyrethroid 조합의 상승작용을 입증하지 않는다. 혼합독성 결론은 개별물질 자료와 혼합물 자료를 분리하고, ECHO 무연관 및 PEG GDS 무연관 같은 반례를 반드시 병기해야 한다.

## 원문 링크

- [NHANES 성인 우울, 2022](https://pubmed.ncbi.nlm.nih.gov/35904735/)
- [ESPINA 우울·불안, 2026](https://pubmed.ncbi.nlm.nih.gov/42068652/)
- [California PEG 우울·불안, 2020](https://pubmed.ncbi.nlm.nih.gov/33336137/)
- [NHANES ADHD, 2015](https://pubmed.ncbi.nlm.nih.gov/26017680/) 및 [부분 중복 NHANES 분석, 2014](https://pubmed.ncbi.nlm.nih.gov/25192380/)
- [한국 반복측정 ADHD, 2022](https://pubmed.ncbi.nlm.nih.gov/35134717/)
- [Odense ADHD, 2019](https://pubmed.ncbi.nlm.nih.gov/31229776/)
- [PELAGIE 행동, 2017](https://pubmed.ncbi.nlm.nih.gov/28250046/), [VHEMBE 행동, 2022](https://pubmed.ncbi.nlm.nih.gov/35798156/), [Mount Sinai 행동, 2017](https://pubmed.ncbi.nlm.nih.gov/28811173/)
- [MARBLES ASD, 2020](https://pubmed.ncbi.nlm.nih.gov/33220244/), [ECHO ADHD 혼합물, 2026](https://pubmed.ncbi.nlm.nih.gov/42727482/)
