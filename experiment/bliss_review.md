# 혼합효과 유형을 판단할 수 있는 자료인가

2026-12-20에 재검토했다. [48쌍의 적격성 판정표](tables/priority_bliss_screen.csv)에서 동일 조건의 두 단독 효과와 혼합효과가 모두 기록된 조합은 **0/48쌍**이었다. 이는 저장된 추출물에서 기준을 충족한 조합의 수다. 각 조합의 효과 크기와 방향은 미정이며 실제 효과 열은 결측으로 보존했다. 후보 선정은 [공통 노드 비교](tables/recheck_decision.csv)를 따른다.

[후속 비교 실험](neuro_comparison.md)에서 사람 코호트 4편과 사람 유래 세포 연구 3편의 실제 관측과 각 논문의 기준을 대조했다. 기존 검색 결과에서 458개 고유 PMID를 다시 선별하고 다른 종의 직접 관측과 검색어 오연결도 기록했다.

## 무엇을 비교했는가

| 조사 범위 | 관측 단위 | 판정에 미친 영향 |
|---|---|---|
| [PubChem 신경계 자료](../data/pubchem_aop442_neuro_assays.csv) | 사건 1983에 매핑된 랫드 세포에서 두 물질의 AID, 시험계, 시험명이 같고 세포독성 대조를 뺀 시험 | 4쌍에 공통 시험이 있었다. 단독 물질의 활성 표지와 농도로 혼합 반응률을 구할 수 없다. |
| [기존 문헌 검토](../data/papers48_review.csv)와 [임상 등록 검토](../data/trials48_pair_screen.csv) | 후보별 문헌 검색과 [등록 연구 5건](../data/trials48_shared_studies.csv)의 처치군·평가변수 | 4번과 8번 조합은 최초에 각 100건만 수집했다. [추가 조회](tables/audit5_literature.csv)로 159건과 329건을 모두 회수하고 [추가 검토한 37행](tables/audit5_screen.csv)을 대조했다. 전체 논문의 전문을 심사한 결과로 일반화하지 않는다. |
| [인체 관측 자료](../data/pair_human_review.csv) | 감시 사례, 국소 증상, 이상반응 보고 | 단독 비교군의 부재, 다른 성분과의 동시 노출, 관측 단위의 차이를 기록했다. |
| [추가 PubMed 검토](tables/interaction_literature_review.csv) | 세 후보 검색 3·10·6건, 대사 검색 1건. 중복 제거 후 17편의 제목·초록과 방법론 2편 | 각 PMID의 검색군과 제외 근거를 기록했다. 검색 조건에 맞아도 사람 연구 또는 실제 혼합효과 연구인지 다시 확인했다. |

## 세 후보에 적용한 판단

- **PBO + prallethrin**은 [19개 공통 시험 중 신경계 17개](tables/priority_event_audit.csv)에서 두 물질 모두 활성 2개, 서로 다른 판정 5개, 모두 비활성 10개였다. 혼합 처리군이 없어 두 성분이 각각 활성인 비율 2/17을 혼합효과로 사용할 수 없다. 공통 노드 65개, 평가 가능 20쌍 중 1위라는 선정 근거는 유지된다.
- **Permethrin + prallethrin**에는 같은 기준의 공통 신경계 시험 32개가 있지만 별도의 단독 물질 기록이다. EPA와 PubChem을 모두 제외한 12쌍 비교에서 공통 노드 6개로 선두가 되는 조건부 대안이다.
- **PBO + pyrethrins**의 [CDC 34/94](https://www.cdc.gov/mmwr/preview/mmwrhtml/mm4922a3.htm)는 이미 보고된 질환 사례에서 신경계 증상이 있었던 수다. 노출집단의 반응 확률과 단독군 자료가 없어 증상 감시 근거로 사용한다. [임상시험 PMID 28266704](https://pubmed.ncbi.nlm.nih.gov/28266704/)도 다른 제형과 비교한 연구다.

## Bliss 독립 기준과 수업용 검산

[Lederer 등, 2019, 식 8](https://pmc.ncbi.nlm.nih.gov/articles/PMC6901947/)과 [Ryall과 Tan, 2015](https://pmc.ncbi.nlm.nih.gov/articles/PMC4348553/)의 독립작용 기준을 적용했다. 같은 종·시험계·평가지표·측정 시점·대조 기준·대응 노출 조건에서 효과가 커질수록 값이 커지는 0~1 척도를 전제로 한다. 단독 효과 A와 B의 독립 기대값은 **A + B − A × B**다. 비교량은 **Δ = 혼합효과 − 독립 기대값**이다.

[14주차 교안 11쪽의 가상 입력](tables/priority_bliss_example.csv)은 단독 효과 30%와 40%로 기대값 58%를 얻는다. 가상 혼합효과 40%, 58%, 75%는 각각 Δ −18, 0, +17%p로 길항·상가·상승의 계산 예가 된다. 어느 후보의 실측치도 아니다. 실제 추정치에는 불확실성이 따르므로 점추정치의 부호만으로 유의한 효과를 판정하지 않는다. 차이가 유의하지 않다는 결과만으로 동등성을 주장하지 않는다. [랫드 11종 연구](https://pubmed.ncbi.nlm.nih.gov/20019907/)의 용량 상가 모형과는 기준과 대상이 다르다.

## Figure 5에서 Figure 6과 결론으로

[ChEMBL 37의 저해 기록](../data/interaction/activity_17706609.json)과 [혼합 기전 선별 기록](../data/interaction/activity_5066653.json)을 [사람 CYP3A4, P08684](../data/interaction/P08684.json)와 대조했다. 억제제와 기질을 함께 선별한 기록 자체에는 저해 방향을 부여하지 않는다. PBO의 단백질 저해 근거와 prallethrin의 체내 노출 변화 가설은 근거 수준이 다르다. 후자는 CYP3A4의 실제 대사 기여와 다른 경로의 보상 정도에 달려 있다. [E08과 E10](tables/priority_network_edges.csv)은 점선으로 유지한다. AOP 442의 나트륨 통로와 신경 신호 변화는 물질군에서 추론한 연결이다.

[PMID 42694149](https://pubmed.ncbi.nlm.nih.gov/42694149/)는 다른 공동 노출 성분과 기관지 세포를 다뤘다. 최종 조합의 사람 대사나 신경계 반응 자료로 전용하지 않았다. Figure 6은 단독 시험의 범위와 혼합효과 자료의 공백을 보여 준다. 이 조건은 결론에서도 유지한다.

## 검산과 추적

[DB 요청 기록](../data/interaction/requests.json)에 조회 시각, URL, 실제 검색식, 응답 해시를 보존했다. [PubMed 서지](../data/interaction/bibliography.json), [ChEMBL 버전](../data/interaction/chembl_status.json), UniProt 2026_04의 자료와 [공통 출처대장](../data/source_register.csv)을 연결했다. 직접 검토한 초록의 원문은 재배포하지 않는다. 각 기록의 판독은 수동이고, [계산 코드](../skill/scripts/analysis/bliss_screen.py)는 검색 건수·식별자·판독표를 대조하고 후보별 적격성을 집계한다. 미기록·방향 미상·질적 활성 판정은 숫자로 대체하지 않는다.

독립 재현은 고정 스냅샷으로 실행된다. 선택적인 [공개 DB 수집기](../skill/scripts/collection/collect_interaction.py)는 별도 신규 경로에만 결과를 쓴다. 검색 결과가 바뀌면 추가하거나 누락된 PMID와 시험군을 다시 검토한다. [그림별 재현 명세](../skill/references/study/priority-replay.md)에 파일과 작도 순서를 기록했다.
