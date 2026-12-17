# 공통 노드로 다시 선정한 조합과 반례

교안의 공통 노드 기준으로 **piperonyl butoxide(PBO) + prallethrin**을 분자 상호작용 후속 연구에 선정했다. 사람의 증상 감시에는 **PBO + pyrethrins**를 유지한다. Pyrethrins는 여러 성분을 포함하는 명칭이고 prallethrin은 별도 물질이다. 세 후보에서 사람의 상승작용은 미확정이다.

## 1. 무엇을 세었는가

[제품 목록](../data/chemical_inventory.csv) 111건에서 36개 물질의 가능한 630쌍 중 48쌍이 함께 등재됐다. [통합 연결](tables/expanded_edges.csv)의 screen 등급에서 양쪽이 공유하는 Entrez ID를 한 번씩 센다. 이 유전자들을 통해 [CTD](../data/ctd_neuro_mental_gene_disease.csv)에 연결되는 정신질환 MeSH ID도 중복을 제거해 더했다. 유전자와 질환 수는 서로 의존한다. 이 합계는 비교를 위한 지표이며, 노출량·위험 확률과 단위가 다르다.

[분모 확인](tables/recheck_coverage.csv) 결과 양쪽 모두 매핑이 있는 20쌍 중 2쌍은 관측된 공통 유전자가 0개다. 나머지 28쌍은 한쪽 이상 자료가 없어 순위에서 제외했다. 같은 점수에는 같은 순위를 부여했다.

| 후보 | 전체 유전자 + 질환 | 전체 순위 | 두 DB 제외 후 합계와 순위 | 제품 동시 등재 |
|---|---:|---:|---:|---:|
| PBO + prallethrin | 46 + 19 = 65 | 1/20 | 0, 공동 5/12 | 3/111 |
| Permethrin + prallethrin | 35 + 17 = 52 | 2/20 | 6, 1/12 | 1/111 |
| PBO + pyrethrins | 7 + 9 = 16 | 11/20 | 1, 4/12 | 8/111 |

PBO + pyrethrins의 동시 등재 단측 p=0.0001984, 630쌍 보정 q=0.125였다. PBO + prallethrin의 동시 등재 보정 q=1.0이다. 제품 수와 증상 신고 수는 각각 다른 자료에서 얻었다.

[순위 도표](figures/priority_ranks.png) · [192행 원계산](tables/recheck_node_sensitivity.csv) · [결정별 근거](tables/recheck_decision.csv) · [제품 빈도·Jaccard](tables/audit5_ranking.csv)

전체 선두는 유전자 수만 세거나 Jaccard 46/133을 적용해도 1위다. 각 조합의 [영향이 가장 큰 유전자 하나](tables/recheck_hub_impact.csv)를 제외하면 선두에서는 NR3C1이 빠지고 60개로 1위를 유지한다. 반면 DB 제외는 더 큰 차이를 만들었다. 전체, PubChem 제외, EPA 제외, 동시 제외 시 평가 가능 쌍은 20·18·17·12쌍이다. 동일한 12쌍만 비교해도 선두의 노드 수는 65·50·65·0개로 변했다. 두 DB에는 같은 시험이 반영될 수 있어 각각 하나씩 지웠을 때의 순위 일치를 독립 검증으로 해석하기 어렵다.

## 2. 공통 표적과 혼합 독성 가설을 어떻게 구분했는가

[근거 네트워크](figures/priority_network.png) · [연결별 종·식별자·조건](tables/priority_network_edges.csv) · [동일 시험 대조](tables/priority_matched_assays.csv) · [선별 후 순위](tables/priority_assay_sensitivity.csv)

- PubChem CID 5794와 9839306의 별도 시험에서 사람 표적 AID 2283374가 겹친다. SLC6A3(Entrez 6531)에서 조현병(MeSH D012559)으로 이어지는 근거는 별도의 CTD 문헌 연결이다. 동일한 AID가 양쪽에 있는 57건 중 표적이 여럿이거나 CYP 표기가 충돌하거나 DT40 문맥을 가진 기록 등을 걸러 48건을 남겼다. 유전자 31개와 질환 14개로 해당 조건에서 평가 가능한 9쌍 중 1위였다.
- ChEMBL 활동 5066653의 PBO–CYP3A4 수치 501.2 nM은 효력 기록이다. 작용 방향과 체내 농도 변화는 따로 확인해야 한다. 대사 변화가 prallethrin의 내부 노출과 신경계 반응에 영향을 줄 가능성을 검토했다. 단순 가산 효과와 공통 시험 패널에 따른 중복도 경쟁 설명이다.
- AOP 442에서 나트륨 채널 결합(1353), 게이팅 변화(1977), 인지기능 저하(402)로 이어지는 사건은 계열 수준의 자료다. 이 조합에 적용한 연결은 점선으로 표시했다. 같은 조건의 단일 성분과 혼합물에 대해 가산 예측과 관측 반응을 비교한 사람 자료는 확보되지 않았다.

### 같은 사건에서 변화 방향까지 일치하는가

[PubChem 신경계 시험 추출본](../data/pubchem_aop442_neuro_assays.csv)에서 두 물질 모두에 대해 신경 발화 관련 사건 KE 1983으로 분류된 AID를 대조했다. [19건의 대조표](tables/priority_event_audit.csv)에서 세포독성 판독 두 건을 뺐다. 남은 17건 중 양쪽 활성 2건, 양쪽 비활성 10건, 판정 불일치 5건이었다. 모두 랫드 일차세포 자료다. 서로 연관된 판독 항목을 독립 연구로 세지 않았다. 키워드로 연결한 별도 시험의 활성 표지만으로는 같은 방향의 신경 변화를 판단하기 어렵다.

[AOP 442](https://aopwiki.org/aops/442)의 마지막 구간은 [해마 생리 변화 KE 758](https://aopwiki.org/events/758) → [KER 748](https://aopwiki.org/relationships/748) → [인지기능 저하 AO 402](https://aopwiki.org/events/402)다. 저장된 [사건별 자료](../data/aop442_key_event_chain.csv)에서 KE 758의 사람 적용성은 Moderate, AO 402는 High로 구별된다. 발달기 해마 사건과 개인 수준 인지 결과의 관측 단위가 다르다.

## 3. 데이터베이스 선택이 결론에 미치는 영향

[STRING 매핑](tables/priority_string_mapping.csv) · [채널별 NetworkX 재계산](tables/priority_string.csv) · [경로 검정 전체](tables/priority_pathways.csv) · [중심 경로](tables/priority_pathway_summary.csv)

STRING 12.5의 첫 결과가 VDR을 CYP27B1로 배정했다. 이 행과 응답이 없는 XRCC6P1을 제외하고 사람 단백질 44개의 정확한 ID로 다시 조회했다. [최초 응답](../data/priority_string/sources.csv)은 오류 추적용이고 [재조회](../data/priority_string/resolved/sources.csv)가 분석 입력이다. 결합 점수 0.7 이상 기능 간선은 120개였다. 비문헌 채널 중 하나 이상이 양수인 간선 115개, 실험 채널이 양수인 간선 68개, 실험 점수 0.7 이상 간선 18개였다. 각 기준은 기존 간선의 필터다. 문헌 채널을 제거해 결합 점수를 다시 추정한 값과 구분한다. 별도 물리 네트워크는 26개다. 표적을 엄격히 선별한 31개 중 30개가 매핑되어 기능 간선 68개와 물리 간선 8개가 남았다.

경로는 단측 초기하검정을 적용하고 라이브러리·배경·선별 조건별로 BH 보정했다. 주분석에서 두 물질의 합집합 133개 중 공통 46개를 대조했다. KEGG hsa00980은 8개가 겹치고 218개 경로 보정 q=0.0636, Reactome R-HSA-211981은 10개가 겹치고 612개 보정 q=0.0597이었다. 두 결과 모두 5% 기준을 넘었다. 같은 배경에서 엄격한 31개로 좁히면 KEGG q=0.00330, Reactome q=0.191이었다. 전체 프로젝트 1,321개를 배경으로 공통 46개를 검정하면 KEGG q=0.00000332다. 대사 경로의 근거 강도는 시험 선별과 배경에 따라 달라진다.

## 4. 사람 자료와 개인차

[사람 자료 비교 그림](figures/priority_human.png) · [후보별 집계](tables/priority_human.csv) · [GEO 유전자별 검정](tables/priority_human_geo.csv) · [NHANES 개인차](tables/h5_nhanes_modifiers.csv) · [ClinPGx 조회](tables/priority_pgx.csv)

분자 선두의 CTD 공통 질환은 넓은 기준 2개에서 엄격한 기준 0개로 줄었다. 확장된 공통 유전자를 경유한 19개와 연결 규칙이 다르다. 저장된 GSE53987 뇌 조직 9개 대조와 GSE251778 혈액 1개 대조를 재분석했다. 830행은 조합·유전자·대조의 조합이며 일부 유전자는 후보 간에 중복된다.

| 후보 | 한 번 이상 검정한 유전자 | 유전자 × 대조 행 | 각 대조 전체 유전자 BH q < 0.05 | 사람 맥락 자료 건수 |
|---|---:|---:|---:|---:|
| PBO + prallethrin | 45/46 | 428 | 0 | 0 |
| Permethrin + prallethrin | 35/35 | 335 | 2 | 0 |
| PBO + pyrethrins | 7/7 | 67 | 0 | 2 |

우울증 혈액 대조에서만 CD69(q=0.0304)와 NR4A2(q=0.00414)가 남았다. 성별과 측정 플랫폼의 영향이 얽혀 있고 해당 연구는 농약 노출을 측정하지 않았다. [사람 맥락 자료](../data/pair_human_review.csv) 두 건은 감시 기록과 제품 관련 임상 맥락이다. 반복 방문 6회의 각 35명을 고유 210명으로 합산하지 않는다. 제품 라벨 시점과 시험 시점도 다르다.

NHANES 2013–2014 주모형 1,640명과 양쪽 검출군 1,448명을 분리했다. 소변 3-PBA가 두 배일 때 PHQ-9 기울기 차이를 성별·연령·교육별로 비교했다. Taylor 및 BRR 95% 구간이 모두 0을 포함했고 세 Taylor 검정의 최소 BH q=0.286이었다. 이 지표로 특정 제품이나 개인별 위험을 식별하기 어렵다. [ClinPGx 원응답과 문헌](../data/priority_pgx/sources.csv)에서 PBO·prallethrin·pyrethrins의 정확한 이름은 일치하지 않았고 permethrin과 warfarin은 매핑됐다. rs35599367의 CYP3A4*22 연관 [연구](https://pubmed.ncbi.nlm.nih.gov/21903774/)는 타크로리무스 투여 맥락으로 한정한다.

## 5. 재현에 필요한 파일

[DB별 질문과 추출량](tables/db_questions.csv)과 [시도·오류·수정](tables/analysis_corrections.csv)의 D/E 코드는 [도표 근거 목록](display_sources.csv)에 연결된다. 이전 [두 조건 검토](week14_review.md)와 [감시 분석](solar5.md)의 결과는 원래 질문에 한정해 사용한다. [차트 재현 명세](../skill/references/study/priority-replay.md)와 [분석 검증기](../skill/scripts/priority.py)가 추가 분석표 17개와 그림 3개의 입력·출력 무결성과 재계산을 점검한다.
