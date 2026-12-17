# 분석 기록 및 판단 근거

## 분석 질문과 범위

1. 현재 화학물질 목록에서 각 데이터베이스의 관련 레코드가 어느 정도 확보되었는가?
2. CAS RN, CID, ChEMBL molecule/target ID, Entrez Gene ID, gene symbol, pathway/disease ID로 어떤 자료를 연결할 수 있는가?
3. 신경독성·신경/정신질환·AOP 자료는 화학물질 주석과 어떤 간접 연결을 제공하는가?
4. 사례에서 함께 보고된 화학물질 쌍의 데이터베이스 주석은 어디서 겹치며, 무엇을 결론낼 수 없는가?

이 분석은 DB 추출본 기반 탐색이다. 혼합물 실험의 효과 크기나 상승/상가/길항 분류를 추정하지 않는다.

## 데이터 흐름과 조인 계약

| 경로 | 키와 처리 | 산출 및 해석 |
|---|---|---|
| 물질 목록 → CTD chemical-gene | CAS RN exact match; CTD의 directness, evidence type, PMID 유지 | CTD 화학물질-유전자 상호작용. CAS 미매칭은 추출본 내 기록 없음 |
| 물질 목록 → ChEMBL | molecule ChEMBL ID 및 물질명; `identity_match_level` 유지 | 344 activity 행. 정확 구조, 후보 구조, 입체이성질체, 대표 fragment를 한데 동등하게 취급하지 않음 |
| 물질 목록 → PubChem | CID 및 추출 목록 내 물질명; SID/AID, 활성 판정, 표적/시스템 종 유지 | 547 assay 레코드. 대부분 비인간이고, 단독 물질 시험 맥락 |
| CTD chemical-gene → CTD disease-gene | Entrez Gene ID 교집합 | 화학물질→유전자→질환 간접 근거 사슬. 직접 인과가 아님 |
| 우선순위 유전자 → GEO/Expression Atlas | HGNC gene symbol; 원 Entrez 값도 보존 | 이질적인 연구/모델/대비의 맥락 정보. 화학물질 특이 효과가 아님 |
| 우선순위 유전자 → g:Profiler pathway | gene symbol, pathway native ID | 전역 입력 유전자 목록의 enrichment 연결. 조합별 enrichment가 아님 |
| 사례별 화학물질 → CTD 주석 | 사례 ID로 동시 등장 쌍 구성, 물질 CAS로 각 CTD 유전자 집합을 찾고 Entrez 교집합 계산 | 후보 쌍의 주석 중첩만 보여줌. 공동 노출 또는 상호작용 측정이 아님 |
| AOP-Wiki → VGSC/assay/경로 문맥 | AOP 사건 ID 및 명시된 유전자 가족 crosswalk | 기전 프레임. VGSC family mapping은 개별 화학물질의 표적 결합 증거가 아님 |

각 조인의 매칭 수와 행 수는 `tables/join_audit.csv`에 기록했다. 일대다 연결 후 행 수는 원 물질 수·독립 실험 수와 구별했다. ChEMBL의 분자 정체성 불확실성과 CTD의 증거 직접성도 edge 레코드에 남겼다.

## 결과 요약

- 36개 화학물질, 111개 사례에서 동시 등장 물질 쌍 48개를 구성했다.
- ChEMBL에는 344 activity 레코드가 있으며, 그중 정확 구조로 표시된 레코드와 후보/유사 구조 레코드는 별도 취급했다. 전체 행 수를 확정 활성 수로 읽지 않는다.
- PubChem 547건의 판정은 Active 311, Inactive 208, Inconclusive 23, Unspecified 5이다. 인간 표적+인간 시스템 분류는 4건, 인간 시스템만 해당 95건, 비인간 445건, 분류 불명 3건이다. `Active`는 해당 assay의 판정이며 인간 신경독성 또는 혼합효과 판정이 아니다.
- CTD 화학물질-유전자 자료는 standalone 1,484건, cotreatment 735건, nested modifier 357건, analog 6건으로 directness가 달라 이를 통합해 독립적인 직접 표적 수로 보고하지 않았다.
- 우선순위 유전자 점수는 자료 통합·선별용 점수다. 상위 SCN 계열 유전자의 점수가 높더라도 개별 물질의 표적 작용 또는 독성의 인과 가능성을 수량화한 것은 아니다.
- Permethrin–Prallethrin은 standalone CTD에서 공유 Entrez ID 4개(2099, 2100, 5468, 8856), 전체 CTD directness 포함 시 5개다. Pyrethrins–Peppermint oil은 standalone 3개(1555, 1576, 8856)다. 두 결과 모두 문헌/주석 중첩이지 동시 처리시험이 아니다.
- Piperonyl butoxide–Pyrethrins는 8개 사례에서 동시 등장하지만 공유 standalone CTD 유전자 주석은 0개다. 이는 현재 추출/조인 범위의 0이며 생물학적 무효과를 뜻하지 않는다.

## 해석 및 후속 분석에 필요한 입력

혼합효과 분석을 실제 수행하려면 화합물 식별자, 단일 및 혼합 노출 농도, 동일 종·세포/조직·노출 시간·endpoint, 대조군, 반복수, 원 반응값 또는 효과크기가 포함된 비교 자료가 필요하다. 이후 적합한 기준모델(예: concentration addition 또는 independent action)을 사전 지정하고, 용량 범위·불확실성·통계적 상호작용을 평가해야 한다. 지금의 제품 사례 쌍 및 주석 집합은 후보 우선순위 자료로 사용할 수 있으나 그 계산을 대신하지 못한다.

정신질환과 개인차에 대해서도 질환 정의, 조직/모델, 대조 조건, 유전형·성별·연령 등 실제 효과 수정 인자, 효과 방향/크기 및 다중검정 정보를 확보하기 전에는 단순 유전자-질환 연결이나 주석 빈도로 개인별 차이를 주장할 수 없다.

## 분석 실행 기록

- 스크립트: `../skill/scripts/analysis/analyze_data_links.py`
- 입력: `../data/`의 고정 추출 파일
- 생성: `tables/` 13개 CSV, `figures/` 6개 PNG
- 확인된 실행 명령을 제출 루트 기준으로 표기하면 `python skill/scripts/analysis/analyze_data_links.py`이다.
- 출력 요약: `chemicals=36`, `cases=111`, `co-occurring_pairs=48`, `chemical-target edges=2853`, `chemical-gene-disease bridges=7880`, `shared-gene rows=9`
- 별도 통계검정이나 혼합독성 모델 적합은 수행하지 않았다.
