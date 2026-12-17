# 초기 자료와 연결 경로

보고서 재현에는 data의 동결 추출본과 experiment의 계산표를 사용한다. 이 폴더는 최초 자료 수집과 사람 발현 분석을 추적할 때 참조한다. 새 DB 조회 결과는 현재 연구 결과와 섞지 않는다.

- inventory에는 수업용 원본, 36개 성분을 정리한 분석본, 연구 범위 확인용 INCB 대조표가 있다.
- ctd에는 최초 수집기의 화학물질–유전자 입력이 있다.
- geo에는 GSE53987과 GSE251778의 초기 차등발현 결과가 있다. 보고서의 전체 유전자 보정 결과는 [후속 실험](../../experiment/priority_review.md)을 따른다.
- atlas는 대조 설명과 발현 분석용 발췌본이다. 원본 de_long.parquet 4,533,743행에서 종이 Homo sapiens, 분류가 exposure 또는 disease, neural이 참인 대조의 accession과 contrast_id를 연결해 763,923행을 남겼다. 두 식별자와 gene_name, gene_id, log2fc, fdr만 저장했다. 유의성 기준은 [수집 코드](../../skill/scripts/collection/original_update_neurotox_data.py)의 build_expression_evidence에서 적용한다.

기존 자료 검산에는 별도 다운로드가 필요 없다. 초기 엑셀과 Parquet을 직접 읽을 때에만 openpyxl과 pyarrow가 추가로 필요하다. 최초 수집 스크립트 원문은 data/evidence_manifest.csv의 SHA-256에 맞추어 텍스트로 보존했다.

분석용 성분표 `inventory/Insecticide_Ingredient_Combinations_Analyzed.xlsx`의 제출 사본에서는 Excel이 저장한 이전 사용자 폴더 경로만 제거했다. 모든 시트의 값과 수식은 원본과 동일하다. `sha256.txt`는 제출 사본 기준이며, 경로 제거 전 원본의 SHA-256은 `6f152d417984cf84d85114520053bb2771e85852552ff16014fb44052fb1b57a`이다.
