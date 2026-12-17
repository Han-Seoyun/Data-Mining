# 기말 프로젝트 데이터 연결 분석

현재 판단은 [공통 노드 재선정과 반례](priority_review.md)에 정리했다. [차트·재계산 명세](../skill/references/study/priority-replay.md)를 함께 참조한다. 아래 기존 분석에서 선정한 PBO + pyrethrins는 증상 감시 질문에 한정한다.

## 범위

이 실험 폴더는 `../data/`에 고정된 데이터베이스 추출 파일로부터 계산한 연결 분석, 탐색 결과, 그림을 보관한다. 분석 대상은 화학물질 36종과 원자료의 사례 111건이다. 현재 단계에서 수행한 것은 물질별 DB 커버리지 점검, 식별자 기반 연결, 신경·정신질환 및 유전자/경로 주석 연결, 사례 내 동시 등장 조합의 주석 중첩 비교다.

[초기 사례 선정과 반례](candidate_review.md) · [물질별 누락, 정신질환, 개인차와 연구 범위](coverage_review.md) · [DB 수집 이력](../data/source_register.csv)

주 스크립트가 audit_coverage.py도 실행한다. candidate_assessment.csv와 literature_evidence.csv는 문헌 검토를 통해 작성한 고정 입력이며, 후보 수치가 재계산 결과와 다르면 실행을 중단한다. 기존 분석 기록은 초기 탐색 시점의 기록이다.

## 재실행

Python 3.12에서 [재현용 의존성](../skill/references/requirements.txt)을 사용한다. 제출본의 고정 자료를 유지하며 분석과 그림을 확인할 때는 [독립 실행기](../skill/scripts/reproduce.py)의 오프라인 검사를 실행한다. 아래 경로의 기준은 기말고사 폴더다.

```bash
python -B -X utf8 skill/scripts/reproduce.py
```

초기 탐색을 다시 수행할 때는 별도 작업 사본에서 [분석 코드](../skill/scripts/analysis/analyze_data_links.py)를 실행한다. 이 코드는 `experiment/tables/`와 `experiment/figures/`의 파일을 다시 작성한다.

`tables/analysis_manifest.csv`는 입력·분석 코드·생성물의 상대경로, 크기, SHA-256을 기록한다. 스크립트 재실행 후 manifest가 새 실행 산출물 기준으로 갱신된다.

## 주요 분석 산출물

| 경로 | 내용 |
|---|---|
| `tables/chemical_identifier_crosswalk.csv` | 원 화학물질 목록과 CAS, PubChem CID/ChEMBL 식별 상태 및 CTD CAS 매칭 수 |
| `tables/chemical_database_coverage.csv` | 화학물질별 CTD·ChEMBL·PubChem 추출 커버리지. 0은 이 추출본에 매칭 기록이 없다는 뜻 |
| `tables/chemical_target_evidence_edges.csv` | ChEMBL assay, PubChem assay, CTD 화학물질-유전자 레코드를 원 DB 식별자와 종/근거 유형을 보존해 정규화한 edge 목록 |
| `tables/chemical_gene_disease_bridges.csv` | CTD 화학물질→유전자 및 유전자→질환 링크의 조합. 직접적인 화학물질-질환 인과 근거가 아님 |
| `tables/case_pair_shared_evidence.csv` | 같은 사례에 나온 48개 물질 쌍의 CTD·ChEMBL·PubChem 주석 중첩 수와 사례 수 |
| `tables/case_pair_shared_gene_details.csv` | 중첩 유전자별 CTD 질환·인간 발현 문맥. 화학물질 특이 결과로 해석하지 않음 |
| `tables/aop_gene_pathway_links.csv` | AOP 442와 우선순위 유전자/전역 경로 교차목록. 경로 p값은 조합별 값이 아님 |
| `tables/pubchem_assay_context_counts.csv`, `tables/pubchem_aop442_assay_bridge.csv` | PubChem assay 결과, 인간 관련성, AOP 사건 매핑을 분리해 보존 |
| `tables/join_audit.csv` | 조인 키, cardinality, 입력 고유 ID, 매칭 ID, 출력 행 수, 해석 제한 |
| `tables/figure_selection.csv` | 각 그림이 답하는 질문, 입력, 집계 단위, 선택 이유, 해석 제한 |
| `tables/phase_status.csv` | 프로젝트 목표별 현재 단계의 완료/향후 상태와 근거 경계 |

## 그림

`figures/`에는 DB 추출 행의 규모, 실제 식별자 연결 경로, AOP 442 사건 사슬, 인간 신경독성 유전자 우선순위, PubChem assay의 인간 관련성, 동시 등장 조합의 유전자 주석 중첩을 각각 보여주는 PNG가 있다. DB별 행 수는 이질적인 레코드 단위를 섞어 비교하는 것이 아니며, log 축의 규모 안내로만 읽는다. 유전자 우선순위 점수는 탐색 triage 점수이지 인과 확률이 아니다.

## 현 단계 결과 요약과 한계

- ChEMBL activity 레코드 344건, PubChem assay SID×AID 레코드 547건, CTD 화학물질-유전자 레코드 2,582건 및 CTD 유전자-질환 연결을 분석했다. 이 수치는 서로 다른 유형의 기록이며 독립 실험 수의 비교가 아니다.
- PubChem 기록의 대부분은 비인간 시스템이다. 인간 표적과 인간 시스템을 동시에 갖춘 레코드는 4건뿐이며, 현재 추출에서 인간 VGSC 표적에 대한 직접 화학물질 연결을 확인한 것은 아니다.
- CTD의 화학물질→유전자→질환 연결은 두 curated association을 이어 만든 근거 사슬이다. 해당 화학물질이 질환을 유발했다는 뜻이 아니다.
- 가장 큰 standalone CTD 유전자 주석 중첩은 Permethrin–Prallethrin(Entrez 2099, 2100, 5468, 8856; 한 사례), Pyrethrins–Peppermint oil(1555, 1576, 8856; 세 사례) 등이다. 이는 후속 검토 후보를 정하는 탐색 비교로만 사용한다.
- Piperonyl butoxide–Pyrethrins는 사례 8건에서 함께 등장하지만 이 추출본에서 공유 standalone CTD 유전자 주석이 없다. 기록 부재는 생물학적 효과 부재를 뜻하지 않는다.
- 혼합물과 단일물질의 농도-반응 시험 자료가 이 분석 입력에 없어 혼합효과, 상승작용, 길항작용을 계산하지 않았다.

자세한 조인·시각화 선택·작업 판단은 [`analysis_log.md`](analysis_log.md), 원자료 출처·조회 조건은 `../data/evidence_manifest.csv`와 각 추출 설명 파일을 확인한다.

## 사람 중심 확장 분석

[인체 관찰과 분자 맥락](human_evidence.md) · [교안 적용](course_methods.md) · [GEO](brain_context.md) · [임상시험](clinical_trials.md). 기존 조합 선정 후 추가한 결과다.


[48쌍 사람 근거 및 네트워크 재검토](network48_review.md)에서 최신 선정 판단과 비교표를 확인한다.

[41쌍 DB 보완 및 실제 네트워크](expanded_review.md)에서 최신 확장 결과를 확인한다.

### 사람 중심 추가 분석
[혼합 노출과 유전자·시험 대조](human_joint.md) · [정신건강 연구](psych_studies.md) · [부작용 개인차](reaction_studies.md) · [추정치](tables/joint_markers.csv)
