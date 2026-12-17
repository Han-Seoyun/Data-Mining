---
name: evidence-integration
description: 서로 다른 DB의 chemical–gene–disease/pathway 연결과 조인 손실을 분석할 때 사용한다.
---

# evidence-integration

입력: data/ 추출본. 출력: experiment/tables/ 및 figures/.

skill/scripts/analysis/analyze_data_links.py를 실행한다. join_audit.csv에서 분모가 고유 ID인지 확인한다. CTD는 CAS→Entrez→질환 ID, ChEMBL은 분자/표적 ID와 identity 상태, PubChem은 CID/SID/AID 및 target/system 종을 보존한다. gene symbol 조인은 alias와 종의 한계를 기록한다. evidence edge의 관측/큐레이션/계산 관계를 유지한다. 질환 bridge는 인과가 아니며 전역 pathway enrichment를 특정 조합에 재사용하지 않는다.

실행 순서와 상태 계약은 project-harness.md를 따른다.
