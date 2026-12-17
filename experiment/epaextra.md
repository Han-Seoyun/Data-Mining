# EPA ToxCast 보완 추출

2026-12-15에 미국 EPA의 최신 공개 ToxCast `invitrodb v4.3`을 보완 DB로 확인했다. EPA는 이 릴리스를 2025년 8월 자료로 설명한다. 이번 추출은 EPA가 공개한 assay target mapping과 2026-08-19 PubChem 제출 형식 archive를 사용했다. CTX Bioactivity API는 개인 API key가 필요해 사용하지 않았다.

프로젝트의 36개 물질 중 PubChem CID가 있고, 해당 CID의 동의어에 프로젝트 CAS가 정확히 존재하며 DTXSID까지 연결되는 물질만 포함했다. assay target mapping에서 `ncbi_taxon_id=9606`, `target_type=entrez_gene_id`이고 endpoint 전체에서 Entrez 유전자가 정확히 하나인 경우만 남겼다. 결과 파일의 `PUBCHEM_ACTIVITY_OUTCOME=2`인 Active 기록을 사용했다. 동일 물질–유전자–AID는 하나의 edge로 줄이고 활성 sample 수는 별도 열에 보존했다.

결과는 정확 CAS 20개 중 17개 물질에서 773개 물질–유전자–assay edge와 572개 고유 물질–유전자 연결을 확보했다. 출력의 `aid` 열에는 EPA assay endpoint ID(AEID)를 기록했다. 기존 CTD에서 양쪽 자료가 없어 제한됐던 41쌍 중 10쌍은 양쪽 ToxCast 유전자를 비교할 수 있게 됐다. 이 10쌍 모두 하나 이상의 공통 유전자가 있었다. 전체 48쌍으로는 16쌍이 양쪽 ToxCast 유전자를 가지며 15쌍에 공통 유전자가 있었다.

`data/epaextra_edges.csv`는 원자료에서 필터링한 단일물질 assay edge이며, `data/epaextra_coverage.csv`는 물질별 정체성 및 조회 공백 감사표다. `data/epaextra_pair_coverage.csv`는 이 edge에서 계산한 파생 쌍별 표다.

이 자료는 사람 유래 또는 사람 표적 assay의 **단일물질 생물활성**이다. 사람의 실제 노출·질환·혼합물 시험이 아니다. 같은 유전자를 공유해도 상승작용, 정신질환 위험, 임상 독성을 뜻하지 않는다. 광범위한 스트레스·세포독성 endpoint도 포함될 수 있어 유전자–정신질환 연결에는 별도의 질환 DB 근거와 민감도 검토가 필요하다.

출처는 [EPA ToxCast 다운로드](https://www.epa.gov/comptox-tools/exploring-toxcast-data)와 [invitrodb v4.3 기록](https://epa.figshare.com/articles/dataset/ToxCast_Database_invitroDB_/6062623)이다. 재현 코드는 `skill/scripts/collection/epaextra.py`에 있다. 전체 archive는 약 193 MB이며 프로젝트에는 복사하지 않았다.
