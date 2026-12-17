# 사람 뇌·정신질환 전사체 교차분석

이 분석은 최종 사례인 PBO와 피레트린류의 인간 CTD 단독 상호작용 유전자를 사람 질환 대 대조군 전사체와 교차한다. 해당 사람들에게 살충제 노출을 측정한 자료는 아니다. 따라서 사람 조직에서의 질환 맥락을 확인하는 분석이며 사람 신경독성이나 혼합 상승작용의 시험으로 해석하지 않는다.

## 연구와 대비 검증

- **GSE53987**는 사람 사후 뇌 205개 표본의 GPL570 microarray다. 저장된 NCBI ESummary, GSM 메타데이터, 원 series matrix 검증 기록에서 해마 조현병 15명 대 대조군 18명과 전전두피질 BA46 양극성장애 17명 대 대조군 19명을 확인했다. 조직별 Welch 검정 후 대비별 BH 보정 결과다. 원 CEL을 재정규화하거나 연령·성별·사후간격·약물을 조정하지 않았다.
- **GSE251778**는 사람 전혈 169개 표본의 RNA-seq다. MDD 80명 대 대조군 89명이며 sex와 diagnosis를 포함한 설계로 분석됐다. 성별과 sequencing platform이 완전히 교락돼 있고, 말초혈액 결과를 뇌 발현으로 해석할 수 없다.
- 스크립트의 고정 메타데이터는 위 원자료 검증 결과와 현재 human_neuro_expression_evidence.csv의 연구·질환·조직 표기를 대조한다. 예상 밖 대비나 조직 분류가 나타나면 실행을 중단한다.

## 결과

| 사람 대비 | 선택 조합 CTD 단독 유전자 교차 | 해석 |
|---|---:|---|
| GSE53987 해마, 조현병 대 대조군 | 8개 | ABL1, AIFM1, BAG1, CYCS, MCL1, TNFRSF21, TNFRSF25, TPD52 |
| GSE53987 BA46, 양극성장애 대 대조군 | 0개 | 고정 추출에서 교차 없음 |
| GSE251778 전혈, MDD 대 대조군 | 4개 | CD40LG, FASLG, RIPK2, TNFAIP3 |

상세값은 tables/brain_selected_pair_expression.csv에 log2FC와 보정 p값을 보존했다. 뇌 결과에서는 TPD52가 PBO, 나머지 7개가 피레트린류의 CTD 단독 유전자였다. 전혈에서는 TNFAIP3가 PBO, 나머지 3개가 피레트린류 쪽이었다. 두 물질의 공통 CTD 단독 유전자는 이 교차에서 없었다. 이 결과는 두 성분이 질환 발현을 일으켰다는 증거가 아니라, 두 독립 자료에서 같은 유전자 이름이 관찰됐다는 뜻이다.

정신질환 연결 유전자와 유의 전사체의 교차는 brain_mental_bridge_expression.csv에 별도로 기록했다. GSE53987에서 IL4와 AIFM1, GSE251778에서 IFNG가 연결됐지만 제한 기준인 mental_only_scope=true와 화학물질-유전자 standalone=true를 동시에 만족하는 행은 없다. 이 세 행은 모두 넓은 맥락용이며 최종 정신질환 근거로 승격하지 않는다.

## 재현

프로젝트 루트에서 python -B -X utf8 skill/scripts/analysis/brain_context.py를 실행한다.

입력은 data/ctd_human_chemical_gene_interactions.csv, data/human_neuro_expression_evidence.csv, experiment/tables/audit_mental_unique_links.csv다. 출력은 experiment/tables/brain_*.csv 네 개다. 네트워크에 접근하지 않는다.

원 GEO 분석은 기존 psychiatric_geo 결과의 해시·표본 메타데이터·공식 파일 검증에 의존한다. 제출 폴더의 고정 추출본에서는 원 CEL 또는 raw count부터 DEG를 다시 계산하지 않는다. 따라서 이 스크립트가 검증하는 범위는 연구 표기, 대비, 조직 분류와 고정 유전자 결과의 재교차다.
