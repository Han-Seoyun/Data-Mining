# 사람 자료로 검토한 혼합 노출과 신경·정신건강

**판정**  PBO(piperonyl butoxide)와 천연 pyrethrins는 급성 증상 감시 사례로 유지한다. 이 자료에서 두 성분의 독립 효과와 혼합 효과를 같은 조건에서 비교한 인체 연구는 확인하지 못했다. 상승작용, 특정 정신질환 유발, 개인별 위험도는 판단할 수 없다.

## 무엇을 직접 관찰했나

|자료|관찰 결과|적용 범위|
|---|---|---|
|[CDC 제품 관련 감시](https://www.cdc.gov/mmwr/preview/mmwrhtml/mm4922a3.htm)|질병 신고 94건 중 신경계 증상 34건|전체 노출자 분모와 단독 성분 대조군이 없다. 급성 증상과 장기 정신질환을 분리한다.|
|[Horton 등](https://pubmed.ncbi.nlm.nih.gov/21300677/)|임신 후기 개인 공기 중 PBO 상위 노출군에서 36개월 아동 발달지수 차이 약 −3.9점(95% CI −7.49~−0.25)|PBO를 직접 측정한 보조 문헌이다. 함께 조사한 permethrin은 합성 물질이며 발달척도는 정신질환 진단과 다르다. 잔여 교란 가능성이 있다.|
|[정신·행동 연구 13편](psych_studies.md)|성인 우울 증상, 주의력, 아동 발달 결과에서 양성과 불확실한 결과가 공존한다. [부모 보고 ADHD](https://pubmed.ncbi.nlm.nih.gov/25192380/) OR 1.16(0.85–1.58).|합성 pyrethroid 지표 및 대리지표가 중심이다. NHANES 표본 중복, 연령·평가도구 차이로 독립 반복 횟수를 세거나 통합 OR을 계산하지 않았다.|
|[부작용 5편, 비교 14행](reaction_studies.md)|미국 감시 407건의 중증도와 기저질환 보고 여부는 연관됐지만 연령군·성별 차이는 불명확했다.|기저질환 미기록을 건강으로 분류하지 않는다. 임상 섭취 사례와 환경 노출을 합산하지 않는다. 개인별 유전자형·약물·부작용을 동시에 측정한 자료가 없어 개인 예측은 불가능하다.|

## 같은 유전자가 같은 시험을 뜻하는가

[시험별 대조](tables/joint_assay.csv)와 [12개 유전자 연결표](tables/joint_links.csv)는 기존 48쌍 분석에서 선정한 한 쌍의 공통 Entrez ID 7개와 기존 정신질환 연결 후보 6개의 합집합이다(CYP2B6 중복). 이 선택은 탐색적이며 경로 풍부도 검정에 쓰지 않는다.

- **대사**  CYP2B6·CYP3A4는 [Reactome Phase I](https://reactome.org/content/detail/R-HSA-211945)와 [Xenobiotics](https://reactome.org/content/detail/R-HSA-211981)에 함께 속한다. [사람 간세포 연구](https://pubmed.ncbi.nlm.nih.gov/18022748/)의 pyrethrins 관련 mRNA 변화와 PBO 측 별도 시험 결과는 대사 관련성을 검토할 근거다. 전사량, 효소 활성, 사람 체내 약물 농도는 각각 다른 측정값이다. NR1I2의 뇌 RNA는 HPA에서 미검출이다. 간 대사 경로를 뇌의 직접 작용으로 해석하지 않는다.
- **정신질환**  CTD에서 Mental disorder 포함, Nervous system disease 제외 시 공통 7개 중 NR3C1에 우울장애·양극성장애·조현병 등 6개, CYP2B6에 2개, ESR1에 1개 용어가 연결된다. 물질사용 관련 용어도 포함한다. CD40 등 빈칸은 이 필터의 연결 미확인이다. 명칭별 PMID는 원본 ctd_neuro_mental_gene_disease.csv에서 gene_id와 disease_id로 추적한다. 질환 연관 논문이 해당 물질을 시험했다고 간주하지 않는다.
- **시험 일치도**  EPA AEID, PubChem AID, ChEMBL assay ID는 각 DB 내부에서만 비교했다. ESR1은 두 물질의 EPA 시험이 다르다. 유일한 공통 ID는 REV3L 관련 EPA 2131(TOX21_DT40_657_LUC)로 각각의 리포터 결과다. 직접 결합·사람 뇌 시험·혼합 시험으로 세지 않는다. DB 간 중복 시험을 독립 반복으로 세지 않는다.
- **발현 교차 확인**  [GSE53987](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE53987)과 [GSE251778](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE251778)의 기존 유의 결과만 유전자 기호로 연결했다. GEO의 gene_id는 프로브일 수 있다. REV3L 한 건(조현병 해마 238736_at, log2FC +0.372, 보정 p=0.0259)이 겹쳤다. 물질 노출이 없는 질환 비교다. 나머지 공란에는 미측정·비유의·매핑 실패가 섞일 수 있다.
- **단백질**  사람 reviewed UniProt 12건을 GeneID와 HPA Ensembl ID로 대조했다. [117개 유전자–경로 행](tables/joint_pathways.csv)은 Reactome 고유 ID 97개로, 상하위 경로가 중복될 수 있다. HPA brain_distribution은 뇌 영역별 RNA 검출 범위이며 단백질 활성이나 독성을 측정하지 않는다.

## 두 소변 지표와 PHQ-9

![성인 증상 점수와 두 지표의 추정치](figures/joint_markers.png)

[CDC 코드북](https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2013/DataFiles/UPHOPM_H.htm)의 3-PBA와 TCPy(3,5,6-trichloropyridinol)는 선정 조합을 식별하지 않는다. **다른 노출 지표를 이용한 탐색적 상호작용 분석**이다. 2013–14년 20세 이상 1,867명 중 PHQ-9 완결 1,711명, 기존 조정모형 1,661명, 두 지표 완결 1,640명이다. 기존 3-PBA 분석에서 21명이 추가 제외됐다. 검출한계 미만 155명과 51명은 중복 가능하며 CDC 대체값을 유지했다.

|분석|PHQ-9 점수 계수 (95% CI)|
|---|---:|
|동일 1,640명에서 3-PBA 2배당|+0.177 (0.038, 0.316)|
|TCPy도 보정한 3-PBA 2배당|+0.184 (0.046, 0.322)|
|3-PBA도 보정한 TCPy 2배당|−0.109 (−0.310, 0.091)|
|두 로그 지표의 곱항|+0.027 (−0.077, 0.132)|
|두 지표 모두 검출된 1,448명에서 곱항|+0.059 (−0.095, 0.213)|

곱항은 TCPy가 두 배일 때 3-PBA 기울기가 얼마나 달라지는지 나타낸다. 두 구간 모두 0을 포함한다. 점수 척도에서 가산성을 벗어난다는 근거가 불명확하며 작은 효과를 배제하지 못한다. 단회 소변, 단면 설계, 공통 희석, 약물·건강 상태 등 잔여 교란, 여러 탐색 분석에 대한 미보정이 한계다. 증상 점수 변화에 임상적 의미를 부여하지 않는다.

## 재현과 자료 구분

[수집 코드](../skill/scripts/collection/human_joint.py)는 새 출력 디렉터리를 인수로 받는다. data/human/joint/sources.csv에 조회일, URL, 제공 버전, 응답 SHA-256을 기록했다. 원본 전체 대신 필드 추출본을 보존했다. 문헌 표는 수동 발췌이며 블로그·출처 미상 자료는 제외했다. [분석 코드](../skill/scripts/analysis/human_joint.py)는 고정 추출본에서 실행한다. 프로젝트 루트에서 python -B -X utf8 skill/scripts/analysis/analyze_data_links.py 실행 후 보고서 스킬의 verify_figures.py로 대조한다. 온라인 최신 응답이 바뀌면 기존 스냅샷을 보존하고 별도로 검토한다.
