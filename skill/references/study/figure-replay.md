# 기말 보고서 그림 14종 재현 규격

이 문서는 과목별 고정 추출본에 적용한다. 그림을 새로 추측해 그리지 말고 아래 경로의 Python 코드를 실행한다. 실행 도구가 없는 모델은 제공된 그림과 검증 기록을 사용하고 직접 실행 여부를 구별한다. D는 data/, T는 experiment/tables/, S는 skill/scripts/analysis/다. 표기한 그림 이름에 .png를 붙이면 experiment/figures/의 파일명이다.

## 실행과 합격 기준

프로젝트 루트 또는 실행 묶음의 inputs/에서 시작한다. 검증 환경은 Windows, CPython 3.12.1, Matplotlib 3.10.8, NumPy 2.4.1, pandas 3.0.5, Pillow 12.1.0이다. 그림 전용 환경의 버전은 skill/references/study/figure-requirements.txt에 고정했다. Agg, Matplotlib 내장 DejaVu Sans, 흰 배경, 기본 스타일을 사용한다. 자동 여백 자르기와 추가 리사이즈는 끈다.

1. 원본을 다시 쓰기 전에 `python -B -X utf8 skill/scripts/verify_figures.py`를 실행한다. T/analysis_manifest.csv의 SHA-256으로 입력·코드·기존 산출물을 먼저 검증한다. 출력이 다른 경우 새 기준으로 덮어쓰지 않는다.
2. 검증기는 임시 폴더에 고정 입력과 코드만 복사한다. T에서 직접 제공하는 파일은 candidate_assessment.csv, literature_evidence.csv, human_observations.csv 세 개다. 선택 판단과 문헌 추출값은 재계산 대상에서 제외한다. S/analyze_data_links.py의 main → audit_coverage.main → focus_figures.draw → render 순으로 실행한다. 그림별 함수와 색·문구 상수는 아래와 같다.
3. 계산 CSV 33개는 열·행 순서와 표기를 포함하여 파일 해시로 비교한다. PNG 14개는 파일 해시, 크기, RGBA 픽셀까지 일치해야 한다. 실행 종료값 0과 errors 빈 목록을 확인한다. 오류가 나면 baseline은 기준 파일, replay는 재생성 파일, inventory는 파일 목록을 가리킨다. CSV는 키·정렬·결측·인코딩을, PNG는 라이브러리·글꼴·백엔드·문구를 점검한다. 픽셀만 같고 해시가 다르면 메타데이터 차이를 조사하고 완전 일치로 기록하지 않는다.
4. 별도 사본에서 전체 파일을 다시 쓸 때만 `python -B -X utf8 skill/scripts/analysis/analyze_data_links.py`를 실행한다. 핵심 세 장만 별도 출력하려면 `python skill/scripts/analysis/focus_figures.py --out review_figures`를 사용한다. 이 명령은 계산 표가 이미 있어야 한다.
5. 기존 제출 실행에서 선택한 그림 5개는 별도 검증한다. python -B -X utf8 skill/scripts/report_charts.py replay_charts 명령에 새 출력 폴더를 준다. chart-labels.json에 보존한 Solar 레이블과 PNG 해시를 사용한다. 이 명령이 출력하는 다섯 줄 모두 True인지 확인한다. 이 개수는 보존된 실행의 재현 계약이며 새 보고서의 그림 수를 제한하지 않는다. 표본 또는 근거가 바뀌면 검증을 중단하고 검수한다.

## 핵심 그림 공통 구현

S/focus_figures.py의 LABELS가 임시 영어 문구, layout이 배치, note가 하단 근거 주석, draw가 rc_context를 담당한다. 320 DPI, 글자 10 pt, 잉크 #15314A, 파랑 #27649A, 청록 #087B79. fig.suptitle을 맨 위 y=.97에 15 pt 굵게 두고 패널 제목은 (a), (b)와 11 pt 굵게, pad=12로 둔다. 위·아래 경계 .72/.25, 오른쪽 .97. 아래 두 줄은 9.4 pt로 근거와 한계를 적는다. 직접 표기가 범례를 대신한다. 제출 캡션은 그림 바깥 아래에 한 번 쓴다.

### 1. candidate_comparison · 10 × 4.5 in · 3200 × 1440

- T/candidate_assessment.csv의 chemical_a, chemical_b, decision, cases, shared_standalone_ctd를 사용한다. T/audit_pair_diseases.csv의 같은 두 이름을 순서대로 일대일 왼쪽 조인한다. 4행, 모두 both_ctd=True, selected_case 1행이어야 한다. decision 내림차순 후 cases 내림차순으로 정렬한다. PBO 약칭과 peppermint oil 영문 표기는 조인 후 적용한다.
- S/analyze_data_links.py의 make_pair_sets가 D/chemical_inventory.csv의 chemical_name, source_case_ids를 사용해 사례별 이름을 중복 제거하고 두 개씩 묶는다. cas와 D/ctd_human_chemical_gene_interactions.csv의 input_cas를 연결하고 interaction_directness=standalone인 entrez_gene_id 집합의 교집합을 센다. S/audit_coverage.py가 T/case_pair_shared_evidence.csv의 cooccurrence_case_count 및 ctd_shared_entrez_genes_standalone_only와 대조한다.
- 위에서부터 사례 수 8·3·2·1, 공통 유전자 수 0·3·1·4. 두 축 0–9, 눈금 간격 2, 막대 높이 .44, 첫 행 #FFF2C9. 0도 정수로 표시한다. 111개 제품 사례와 48쌍 중 4쌍의 비교다.

### 2. mental_sensitivity · 10.5 × 4.8 in · 3360 × 1536

- 1번과 같은 조인·행 순서. T/audit_pair_diseases.csv의 broad_shared_count, strict_shared_count, strict_shared_ids를 사용한다. T/chemical_gene_disease_bridges.csv의 disease_scope가 Mental disorder를 포함한 행에서 chemical_cas를 목록명에 연결한다. 제한 기준은 chemical_gene_directness=standalone이면서 Nervous system disease 중복을 제외한다. 물질별 고유 disease_id의 쌍별 교집합을 센다. 양쪽 CTD 단독 자료가 없는 41쌍은 결측이다.
- 왼쪽 Broad / Restricted 순서, YlGnBu 0–5 고정, 정수 중앙 12 pt, 3 이상 흰 글자. 행별 값은 (5,2), (3,3), (1,0), (4,2)다.
- 오른쪽은 선택 행의 strict_shared_ids를 |로 분리한다. T/audit_mental_unique_links.csv에서 standalone과 mental_only_scope가 모두 참인 disease_id를 선택하고 disease_name별로 chemical 두 열에 gene_symbol을 중복 제거해 사전순 배치한다. 행 배경 #E5F1F8과 #E2F3EF. pmids의 35663546은 세 연결에 공통인 논문 한 편이다.

### 3. human_variability · 10.5 × 4.65 in · 3360 × 1488

- T/human_observations.csv의 source, label, value, sd, denominator를 파일 순서로 읽고 measure와 unit을 확인한다. source는 T/literature_evidence.csv의 id와 대응한다. L3 전완부 흡수율은 평균 1.9, 2.1과 SD 1.2, 0.6을 그대로 사용한다. 왼쪽 x축 0–4%, 간격 1, 파란 점과 양방향 오차막대, 평균 ± SD 한 자리. 개인별 원시값이나 신뢰구간을 만들지 않는다.
- L5 기존 건강 상태는 71·60·10·4건을 각각 407로 나눠 100을 곱한다. 오른쪽 x축 0–25%, 눈금 0부터 20까지 5 간격, 청록 막대 끝에 소수 한 자리와 정수 건수. 중복 가능한 이력이므로 합계 100%로 정규화하지 않는다. 두 연구의 모집단은 서로 다르다.

## 탐색 그림 6종

S/analyze_data_links.py의 main에서 각 PNG 파일명으로 savefig 호출을 찾는다. 300 DPI, 글자 9 pt, 제목 12 pt, 축 이름 9 pt. 4–8번은 constrained_layout과 ax.set_title, 9번은 fig.suptitle을 사용한다.

### 4. database_extract_coverage · 9 × 5.4 in · 2700 × 1620

D/database_collection_summary.csv의 rows를 숫자로 변환해 오름차순 정렬하고 file에서 확장자를 빼고 밑줄을 공백으로 바꾼다. database가 Integrated 또는 g:Profiler면 회색 #999999, 나머지는 #0072B2. 가로 로그축, 막대 끝 정수 천 단위 쉼표, 우측 아래 색상 설명. 변환 실패는 코드에서 0이 되므로 로그축 적용 전 양수 여부를 확인한다.

### 5. database_connection_map · 14 × 7.5 in · 4200 × 2250

main 내부 box와 arrow로 고정 좌표를 그린 개념도다. CSV를 직접 그리지 않는다. D/chemical_inventory.csv의 chemical_name, source_case_ids, cas, pubchem_cid, chembl_id 및 T/join_audit.csv의 from, to, key, matched_left_ids를 대조한다. 36종·111사례와 AOP 442 사건 1353·402가 고정 문구라서 입력 변경 시 재검토한다. 축 숨김, 실선은 식별자 조인, 점선은 해석·대응 관계. 연결선 #405060, 기본 상자 #F1F4F7, 주요 상자 #E6F0FA, AOP #FFF4D6, 경계 #F4ECEC.

### 6. aop442_key_event_chain · 15 × 4.5 in · 4500 × 1350

D/aop442_key_event_chain.csv의 sequence 숫자 오름차순. event_type, event_id, event_title을 22자 폭으로 줄바꿈해 7개 노드로 표시한다. aop_relationship_record_id가 있을 때만 KER 표기. 축 숨김, MIE #E6F0FA, KE #F0F0F0, AO #D55E00, 화살표는 사건 순서다.

### 7. human_neurotox_gene_priority · 8.2 × 6 in · 2460 × 1800

D/human_neurotox_gene_priority.csv의 evidence_score를 숫자로 변환하고 변환 불가값은 0으로 둔다. 점수 내림차순, gene_symbol 오름차순으로 18개를 선택한 뒤 점수 오름차순으로 가로 막대를 그린다. aop442_neuronal_vgsc_mapping을 소문자 true와 비교한다. 매핑 #0072B2, 나머지 #B9C2CC. 오른쪽 아래 8 pt 범례. 점수는 우선순위다.

### 8. pubchem_assay_human_context · 8.5 × 4.7 in · 2550 × 1410

D/pubchem_aop442_neuro_assays.csv의 human_relevance_class와 activity_outcome별 행 수를 T/pubchem_assay_context_counts.csv의 record_count로 집계한다. 피벗 누락 셀은 0. 아래부터 HUMAN_TARGET_AND_SYSTEM, HUMAN_SYSTEM_ONLY, NONHUMAN, UNKNOWN 순서다. Active #0072B2, Inactive #B9C2CC, Inconclusive #E69F00, Unspecified #777777 순으로 누적한다. 오른쪽 아래 4열 범례와 끝의 n 정수 합계를 확인한다. 합계 547행이다.

### 9. pair_shared_gene_annotations · 10 × 6.5 in · 3000 × 1950

T/case_pair_shared_evidence.csv에서 ctd_shared_entrez_genes_standalone_only 양수 행과 cooccurrence_case_count 내림차순·chemical_a 오름차순 상위 7행을 합치고 chemical_a, chemical_b로 중복 제거한다. 공통 수·사례 수·영문 표시명 오름차순 안정 정렬 후 배열을 뒤집어 아래부터 그린다. 30자 폭으로 줄바꿈한다. 아래 축은 공통 유전자 수 막대 #0072B2, 위 축은 사례 수 점 #D55E00, 제목 y=.99 아래 2열 범례. CTD 미확보 여부는 T/audit_pair_diseases.csv의 both_ctd로 확인한다. 이 탐색 그림의 0을 생물학적 효과 부재로 읽지 않는다.

### 10. human_survey · 11 × 4.6 in · 3520 × 1472
주 실행이 S/brain_context.py와 S/human_survey.py를 호출한다. D/human/nhanes_2013_adults.csv에서 URXOPM·URDOPMLC·URXUCR·DPQ010~090·CFDDS·CFDAST·CFDDPP·CFDAPP·RIDAGEYR·RIAGENDR·DMDEDUC2·WTSC2YR·SDMVSTRA·SDMVPSU를 사용한다. 전처리와 분산은 experiment/human_evidence.md를 따른다. T/survey_estimates.csv의 outcome 순으로 PHQ9, CFDDS, CFDAST를 배치한다. Crude, Adjusted, Detected only 순. 320 DPI, DejaVu Sans, 15pt 상단 제목, 11pt 패널명, 점은 beta 소수 두 자리, 가로선은 low~high, n은 정수. 축은 패널별 구간 절댓값 최대의 ±1.18배. 색은 #62758C, #006E75, #326DA1. 0 기준 점선, 별도 범례 없이 행 이름으로 구분한다. 기존 3종과 별도로 고정 분석 그림만 재현한다.


## 11. network48

S/analyze_data_links.py → S/network48.py main → plot. D/pair_human_review.csv의 chemical_a, chemical_b, record 및 D/papers48_review.csv, D/trials48_pair_screen.csv의 쌍별 요약을 성분명 순서 그대로 일대일 병합한다(관측 문헌은 먼저 쌍별 집계). 그림 계산에는 T/case_pair_shared_evidence.csv의 chemical_a/b, cas_a/b, cooccurrence_case_count와 아래 입력을 사용한다.

- D/ctd_human_chemical_gene_interactions.csv에서 organism=Homo sapiens, interaction_directness=standalone만 남겨 input_cas, entrez_gene_id, gene_forms, interaction_action으로 교집합과 방향을 대조한다.
- D/ctd_neuro_mental_gene_disease.csv의 gene_id, disease_id, slim_mappings, pubmed_ids로 정신질환만 남겨 양측 질환 교집합을 구한다. 양쪽 각각 상대편에 없는 PMID가 있어야 마지막 열에 센다. 폭넓은 기준은 T/audit_pair_diseases.csv의 broad_shared_count를 사용한다. 제한 기준은 strict_shared_ids와 대조한다.
- T/network48.csv에서 ctd_covered=True인 7행만 cases 내림차순 안정 정렬한다. 공통 Entrez ID 수(shared_genes)와 동일 형태·지표에서 방향이 일치하고 충돌이 없는 수(same_direction_clean), mental_broad, mental_shared, mental_nonshared_pmids 순이다. 미측정 41행은 패널 밖에 둔다.
- 11 × 5.8인치, 320 DPI, DejaVu Sans, 맨 위 제목 Shared evidence changes with the inclusion rule(16pt bold), 왼쪽에만 쌍 이름, 패널 제목 12pt bold, 셀 정수 11pt bold. YlGnBu 0–5 공통 척도, 3부터 흰색, 나머지 #15314A. 각 셀에 실제 수를 표시해 별도 범례는 생략한다. 두 하단 주석은 9pt. 결정 해석은 experiment/network48_review.md와 함께 읽는다.


## 12–13. mental_network 및 mental_overview

S/analyze_data_links.py → S/expanded.py main → draw, overview. 기준 입력은 T/network48.csv(chemical_a, chemical_b, ctd_covered), T/chemical_identifier_crosswalk.csv(cas, chemical_name)이다. 11번 CTD 단독 기록에 D/pubextra_edges.csv 및 D/epaextra_edges.csv(chemical_name, gene_id, gene_symbol, aid, source_url)를 결합한다. D/expanded_literature.csv의 cas, tier, gene_id, gene_symbol, source_url에서 negative 제외, grade 및 PEG monostearate는 context로 분리한다. D/chembl_human_target_activities.csv에서 target_organism, target_type, activity_evidence_class, identity_match_level, gene_symbol, uniprot_accession을 검증한다. D/expanded_uniprot.csv의 Entry, Gene Names (primary), GeneID, Organism (ID)로 사람 표적을 확인한다. D/ctd_neuro_mental_gene_disease.csv는 11번 제한 조건에 pubmed_ids 존재와 UniProt 기호·ID 일치를 추가한다.

T/expanded_edges.csv는 물질·ID·기호·출처·URL·등급·accession 순으로 중복 제거 후 사전순 정렬한다. T/expanded_pairs.csv는 기존 48행 순서, T/expanded_paths.csv는 쌍별 질환 ID, 물질 A/B, Entrez ID 문자열 오름차순이다. common_gene=True는 같은 ID가 양쪽에 있는 경우다. 출처를 제외한 뒤 양쪽 비교가 불가능하면 공란이다.

- mental_network.png는 11 × 10.8인치, 제목 19pt. A는 T/network48_diseases.csv에서 PBO와 Pyrethrins의 genes_a, genes_b, disease를 모두 연결한다. B와 C는 expanded_paths의 chemical_a, chemical_b, chemical, symbol, disease, common_gene을 사용한다. 네 질환 순서는 Anxiety Disorders, Schizophrenia, Depressive Disorder, Bipolar Disorder다. draw의 groups와 order가 노드 위치를 고정한다.
- mental_overview.png는 12 × 7.6인치, 제목 20pt. 같은 네 분류에서 status=added 및 common_gene=True로 제한한다. overview의 cs, gs, ds 순서로 세 열을 등간격 배치한다. 두 끝점이 같은 선은 한 번만 그린다. 부제의 쌍 수는 chemical_a/b 중복 제거 결과다.
- 두 그림은 Agg, DejaVu Sans, 320 DPI, 흰 배경, 상단 중앙 제목, 노드 10.5–11pt, 설명 10pt다. 물질 #006B68, 유전자 #27538B, 질환 #843E65. 선의 의미는 문장으로 표기하며 물질–유전자 실선, 유전자–질환 점선이다. 축 눈금과 화살표는 사용하지 않는다. 두 그림 모두 별도 검토용이며 본문 자동 라벨 3종에는 포함하지 않는다.


## 14. joint_markers · 11 × 5.8 in · 3300 × 1740

S/human_joint.py survey → T/joint_markers.csv → plot. D/human/nhanes_2013_adults.csv와 D/human/joint/tcpyr.csv를 SEQN 1대1 결합한다. SAS의 0 잔차(|URDCPMLC|<1e−60)를 0으로 복구한다. RIDAGEYR≥20, RIAGENDR 1·2, DMDEDUC2 1~5, DPQ010~090 각각 0~3인 9문항 합, WTSC2YR·URXOPM·URXCPM·URXUCR 양수, 두 검출 플래그·SDMVSTRA·SDMVPSU 완결 조건을 쓴다. 두 노출 log2를 각 표본의 가중평균으로 중심화한다. 연령·성별·교육 범주·log2 크레아티닌 보정 WTSC2YR 가중 최소제곱, 15층별 2 PSU 영향함수 합산, t(15)=2.131449546. Single, Joint, Product, Detected 순이며 마지막은 URDOPMLC와 URDCPMLC 모두 0이다. 각 모델은 3-PBA, 해당 시 TCPy, 해당 시 곱항 순이다.

위 패널은 0부터 세어 행 0·1·2, 아래는 5·8 순이다. n은 왼쪽, beta 및 low/high는 오른쪽 부호 포함 소수점 3자리, 점과 가로 95% 구간, x=0 회색 기준선, 패널별 독립 x축, 직접 레이블로 범례를 대신한다. DejaVu Sans 11 pt, 상단 suptitle 18 pt, 패널 제목 12 pt, #16658A 및 #99491D, 흰색 300 DPI. 최종 조합 노출과 구분하는 하단 설명을 유지한다. evidence()는 별도로 T/joint_assay, joint_links, joint_pathways CSV를 만든다. 해석 기준은 experiment/human_joint.md에 있다.
