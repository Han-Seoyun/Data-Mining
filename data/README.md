# 고정 DB 추출본

chemical_inventory.csv가 36개 연구 물질과 사례 ID의 기준 목록이다. database_collection_summary.csv는 추출 범위와 행 수를 설명하고 각 원자료 행의 source_url/ID가 출처를 추적한다. evidence_manifest.csv는 추출 시점의 해시 목록으로 출처·조회일 설명을 대신하지 않는다.

원본 추출·파생 자료를 구분한다. human_neurotox_gene_priority 및 pathway priority/enrichment/axis 파일은 통합·계산된 파생 자료로 독립 DB 수에 합산하지 않는다. ChEMBL·PubChem·CTD·AOP-Wiki와 GEO/Expression Atlas 입력은 각 레코드의 종/조건과 함께 읽는다.

보고서 재현은 이 폴더의 고정 추출 자료를 사용한다. 별도 온라인 수집이 필요하면 [수집 코드](../skill/scripts/collection/original_update_neurotox_data.py), [선택 의존성](../skill/references/collection-requirements.txt), [수업 원표와 발현 추출 자료](upstream/README.md)를 확인한다. [최초 수집 코드의 원문](../skill/scripts/collection/source/update_neurotox_data.py.txt)은 이력 대조용이다. 외부 DB의 현재 응답은 저장된 조회 시점과 다를 수 있다.

## 수집 이력과 자료 구분

[출처별 기록](source_register.csv)의 level과 files 열을 함께 사용한다. 원응답은 저장한 AOP JSON, 정제추출은 DB 행을 선별하거나 주석을 추가한 표, 통합은 여러 출처를 합친 표, 파생은 매핑·점수·경로 계산 결과다. 기존 경로와 해시를 보존하기 위해 파일은 이동하지 않았다. 과거 수집 로그에서 확인되지 않는 날짜와 릴리스는 미상이다. 폴더명과 AOP 수정일은 조회일로 쓰지 않는다. 이후 수집 시 실제 조회 시각, 릴리스, 요청 조건, 응답 해시를 함께 남긴다.

복구한 수집 코드는 기존 manifest의 SHA256과 일치한다. 외부 입력은 수업 성분표, CTD 기존 표, gxa_processed의 대조표와 발현 자료, GEO 분석 결과이며 상세 경로는 코드에 있다. 현재 재현 단위는 고정 추출본 이후다.

[사람 대상 확장 자료](../experiment/human_evidence.md)는 human/의 조사자료·단백질·경로·조회기록 및 human_trials.csv를 사용한다. nhanes_2013_adults는 CDC 5개 파일의 정제 통합본이다. human_sources는 온라인 응답 해시이며 현재 저장한 정제본 해시는 experiment/tables/analysis_manifest.csv에 있다.
