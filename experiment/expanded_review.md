# 41쌍 보완 분석과 정신질환 네트워크

2026-12-15 기준. [전체 48쌍](tables/expanded_pairs.csv) · [물질별 간선](tables/expanded_edges.csv) · [질환 경로와 PMID](tables/expanded_paths.csv) · [원래 7쌍의 검토](network48_review.md)

## 새로 비교할 수 있는 범위

양쪽 물질에 사람 유전자 ID를 붙일 수 있는 쌍이 7/48(14.6%)에서 20/48(41.7%)으로 늘었다. 추가 13쌍은 기존 결측 41쌍의 31.7%다. 사람 표적에 대한 체외시험도 포함한 탐색 기준이다. 기존 CTD 단독 기준의 결과는 그대로 보존했다.

| 기존 41쌍의 최종 상태 | 쌍 수 | 해석 |
|---|---:|---|
| added | 13 | 양쪽 유전자 비교 가능. 11쌍에서 공통 유전자 확인 |
| context_only | 15 | 등급·대표 구조 또는 시험 원료 대응이 불확실해 참고용으로 분리 |
| one_side | 11 | 참고 자료까지 포함해 한쪽만 연결 |
| neither | 2 | 양쪽 모두 이번 기준의 유전자 자료 부족 |

비교할 수 없는 28쌍의 공통 유전자와 공통 질환 수는 빈칸이다. 양쪽을 조회한 뒤 교집합이 비었을 때만 0을 쓴다. 물질별 누락은 missing_screen, 등급 후보는 context_only_materials 열에서 확인한다. 다섯 쌍에 등장하는 인산화 계면활성제(CAS 52623-95-7)는 동일 물질의 사람 유전자 근거가 부족하다. 메토플루트린이 포함된 두 쌍은 양측 미확보다.

## 첫 번째 그림 읽기

![신규 쌍의 네트워크](figures/mental_overview.png)

가독성을 위해 조현병·우울장애·양극성장애·불안장애 네 분류를 골랐다. 새 13쌍 중 8쌍에서 두 성분에 공통인 유전자가 이 중 하나 이상에 연결됐다. 해당 8쌍에서 중복을 제거하면 물질 10개와 유전자 7개가 남는다. 하나의 그림에 합쳤으므로 같은 노드에 닿는 모든 물질이 함께 사용됐다고 추정할 수 없다. 실제 쌍은 expanded_paths.csv의 chemical_a, chemical_b로 확인한다. 네 분류 밖의 경로도 표에 남겼다.

## 기존 선정과 비교

![세 가지 사례](figures/mental_network.png)

A는 기존 CTD 단일물질 자료에서 서로 다른 유전자를 통한 경로까지 보여준다. 자폐스펙트럼 관련 경로는 동일 논문에 의존한다. B는 사람 비교 연구가 있는 델타메트린 + PBO, C는 PubChem 공통 표적이 많은 프랄레트린 + 페노트린이다. B와 C에는 첫 번째 그림의 공통 유전자 규칙을 적용했다. 패널의 선 개수로 순위를 매기지 않는다.

동일한 확장 규칙에서 PBO + 피레트린류는 공통 유전자 7개, 양쪽에서 도달하는 공통 정신질환 분류 12개다. 이 가운데 네 분류에 연결되는 공통 유전자는 NR3C1이다. CTD 단독에서는 공통 유전자가 0개였다. 추가 13쌍 중 두 DB를 각각 빼면 PubChem 제외 시 11쌍, EPA 제외 시 10쌍이 여전히 양쪽 비교 가능하다. 둘을 동시에 제외하면 5쌍만 비교할 수 있고 공통 유전자는 모두 0개다. 검색 범위의 영향이 크다. DB별 수치는 중복될 수 있어 합산하지 않았다.

**판단**　기존 조합은 [CDC 급성 증상 관찰](https://www.cdc.gov/mmwr/preview/mmwrhtml/mm4922a3.htm)의 대표 사례로 유지한다. 추가 자료는 특정 환자에서의 공동 노출이나 진단을 측정하지 않았다. 정신질환 발병, 개인별 위험, 상승작용에 대한 선정 판단은 보류한다.

## 자료와 계산 규칙

- [PubChem BioAssay와 NCBI Gene](pubextra.md), [EPA ToxCast](epaextra.md)는 CAS·CID·DTXSID와 사람 유전자 매핑을 점검했다. EPA의 aid는 AEID다. PubChem과 EPA의 같은 시험이 중복될 수 있다. 개수는 물질별 Entrez ID 집합으로 계산한다. 활성 기록에는 간접 반응과 비특이적 신호도 포함될 수 있다.
- 기존 CTD의 사람 단독 기록과 ChEMBL의 정확 구조·사람 단일 단백질·명시적 활성 및 일치하는 UniProt accession을 포함했다. 이름이 명시된 [델타메트린 세포 연구](https://pubmed.ncbi.nlm.nih.gov/27553674/)와 [람다사이할로트린 연구](https://pubmed.ncbi.nlm.nih.gov/26877835/)는 수동 발췌했다. 사람 유래 세포와 사람 참여 연구를 분리한다.
- [MeSH 페노트린](https://meshb.nlm.nih.gov/record/ui?ui=C006166)처럼 여러 이성질체가 묶이는 경우가 있어 이름만으로 CTD 동의어 자료를 확장하지 않았다. 프로젝트의 d-Phenothrin 및 Zeta-Cypermethrin은 각각 CAS 26002-80-2와 52315-07-8 단위로 해석한다. 이성질체별 근거는 확정하지 않는다. CAS 9004-99-3의 PubChem 대표 구조를 제외해 PubChem 단독 보완 8쌍 중 2쌍은 참고군으로 옮겼다.
- 참고군 15쌍은 에톡실화 피마자유 6쌍, 라우릴 에테르 4쌍, PEG 모노스테아레이트 2쌍, 폴리소르베이트 80 2쌍, PEG 1쌍이다. [Caco-2 수송 연구](https://pubmed.ncbi.nlm.nih.gov/12208453/)와 [Brij·Myrj 효소 연구](https://pubmed.ncbi.nlm.nih.gov/21362475/)의 제제 등급 또는 효소 출처를 일반화하지 않았다. PEG는 [효과 관찰](https://pubmed.ncbi.nlm.nih.gov/21382460/)과 [특정 조건에서 미관찰](https://pubmed.ncbi.nlm.nih.gov/25429513/)이 모두 있다. 음성 결과는 양성 간선에서 제외했다.
- 질환 경로는 CTD의 Mental disorder 중 Nervous system disease 이중분류를 제외하고 PMID와 사람 UniProtKB/Swiss-Prot의 유전자 기호·Entrez ID 일치를 요구했다. 225개 검색 기호 중 IL33R은 기본 기호로 확인되지 않았다. 같은 유전자의 여러 질환 분류나 같은 논문을 독립 임상 연구 수로 세지 않는다. shared_mental에는 양측의 다른 유전자로도 도달하는 분류가 포함된다. same_gene_mental은 동일 유전자가 필요하다.
- data/의 extra 계열은 API·공개 자료 선별본과 DB별 요약, expanded_literature.csv는 수동 발췌, expanded_uniprot.csv는 검증용 조회본이다. experiment/tables/expanded_*.csv는 계산 결과다. 고정 자료 재현은 보고서 스킬의 figure-replay.md를 따른다. 온라인 갱신 시에는 provenance의 pubextra.py, epaextra.py로 먼저 갱신하고 expand_uniprot.py에 새 출력 경로를 준다. 결과는 기존 고정본과 분리해 비교한다.
