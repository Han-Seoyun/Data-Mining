# PBO–prallethrin 공통 노드 1위의 근거 감사를 위한 네트워크

## 질문

전체 screen 등급 자료에서 46개 공통 유전자와 그 유전자를 경유한 정신질환 ID 19개로 1/20위인 PBO–prallethrin이 독립적인 기전 근거에서도 우선 후보인지 검토했다.

## 재현 방법

선행 분석인 `recheck_nodes.py`, `priority_assays.py`의 결과를 사용한다. 저장소 루트에서 `python -B skill/scripts/analysis/priority_network.py`를 실행한다. 스크립트는 저장된 CSV만 읽으며, 다음 네 산출물을 함께 만든다.

- `experiment/tables/priority_network_edges.csv` — 모든 간선의 식별자, 종, 조건, 근거 유형과 해석 한계
- `experiment/tables/priority_network_summary.csv` — 전체 자료와 EPA·PubChem 제외 조건의 순위
- `experiment/tables/priority_event_audit.csv` — 랫드 신경계 시험의 대응과 세포독성 판독 제외 근거
- `experiment/figures/priority_network.png` — 관측·계산 연결은 실선, 분석자 추론은 주황색 점선으로 표시한 네트워크

## 결과

전체 20개 평가 가능 조합에서는 PBO–prallethrin이 공통 유전자 46개와 같은 유전자를 경유한 MeSH ID 19개, 총 65개 노드로 1위였다. EPA와 PubChem screen 자료를 함께 제외하면 공통 유전자와 정신질환 ID가 모두 0개가 되어 12개 평가 가능 조합 중 공동 5위가 됐다. 따라서 이 조합의 공통 노드 1위는 screen 출처에 민감하다.

두 물질이 각각 시험된 AID 2283374의 사람 표적 SLC6A3(Entrez 6531)를 별도의 CTD 조현병 연결(D012559, PMID 16762269)과 대조했다. PBO–CYP3A4의 ChEMBL 활동 5066653은 효력 자료다. PBO가 prallethrin의 체내 노출을 바꾼다는 연결과 prallethrin을 AOP 442의 MIE에 직접 붙이는 연결은 분석자 가설로 점선 처리했다. AOP 442의 MIE 1353에서 AO 402까지의 사슬 자체는 AOP-Wiki 기록이며, 해당 혼합물의 효과를 측정한 결과는 아니다.

[KE 1983 대조](tables/priority_event_audit.csv)는 랫드 세포의 동일 AID 19건에서 세포독성 판독 2건을 분리한다. 나머지 17건의 양쪽 활성·양쪽 비활성·불일치는 각각 2·10·5건이었다. 활성 분류에는 반응 방향이 없다. AOP 단계별 사람 적용성은 [연결표](tables/priority_network_edges.csv)와 [원자료](../data/aop442_key_event_chain.csv)에 구분했다.

## 최종 조합 선정에 대한 의미

PBO–prallethrin은 **전체 screen 공통 노드 기준의 탐색 1위**로 유지할 가치가 있다. 그러나 출처 제거 후 공통 노드가 0으로 감소해, 독립 기전 근거까지 반영한 최종 조합으로 즉시 확정하기에는 불안정하다. 보고서에서는 이 조합을 공통 노드 선두이자 후속 검증 우선 후보로 제시하고, PBO–pyrethrins의 증상 감시 우선순위 및 permethrin–prallethrin의 screen 제외 선두와 구분해야 한다. 사람 상승작용을 분류하려면 동일 조건의 단독군과 혼합군을 둔 대사·독성동태 또는 신경계 endpoint 실험이 필요하다.

## 근거 파일

- `experiment/tables/week14_nodes.csv`
- `experiment/tables/expanded_edges.csv`
- `experiment/tables/expanded_paths.csv`
- `experiment/tables/chemical_target_evidence_edges.csv`
- `experiment/tables/priority_matched_assays.csv`
- `data/pubextra_active_targets.csv`
- `data/chembl_human_target_activities.csv`
- `data/aop442_key_event_chain.csv`

