# PubChem BioAssay로 보완한 41쌍의 사람 표적 근거

## 범위와 판정 규칙

2026-12-15에 `chemical_identifier_crosswalk.csv`의 PubChem CID 21개를 PUG REST로 다시 조회했다. PubChem 동의어에 프로젝트 CAS가 정확히 존재하고, 혼합물·염 개념 레코드가 아닌 경우만 분석 대상으로 삼았다. 이 기준을 만족한 물질은 18개였다. Zeta-cypermethrin은 구조 상태가 정확하더라도 조회 CID 동의어에서 프로젝트 CAS를 재확인하지 못해 제외했다. Pyrethrins와 calcium dodecylbenzenesulfonate는 각각 혼합물과 염 개념이어서 제외했다.

각 적격 CID의 `assaysummary`에서 `Activity Outcome=Active`이면서 `Target GeneID`가 있는 행만 남겼다. GeneID는 NCBI Gene ESummary에서 `Homo sapiens`로 확인했다. 이 과정은 예측 표적을 추가하지 않으며 활성 농도나 사람 노출량을 비교하지 않는다.

## 보완 결과

- 적격 물질 18개 중 14개에서 사람 표적 활성 행이 확인됐다.
- 사람 표적 활성 행은 1,039개였고, 물질–유전자–assay 중복 제거 후 네트워크 간선은 898개였다. 물질별 고유 유전자는 1–127개였다.
- 기존 CTD 양측 자료가 없던 41쌍 중 8쌍은 PubChem에서 양쪽 물질의 사람 표적 유전자를 모두 확보했다. 8쌍 모두 공통 유전자가 하나 이상 있었다.
- 추가로 보완된 쌍은 Prallethrin + d-Phenothrin, Cyphenothrin + Imiprothrin, Deltamethrin + PBO, polyethylene glycol monostearate + Prallethrin, bis(2-ethylhexyl) maleate + d-Phenothrin, Deltamethrin + sodium dodecyl sulfate, polyethylene glycol monostearate + d-Phenothrin, sorbitan monooleate + d-Phenothrin이다.

가장 많은 공통 표적은 Prallethrin + d-Phenothrin의 24개였고, Deltamethrin + PBO가 20개였다. 이 수치는 등록된 BioAssay 활성 표적의 교집합이다. 두 물질을 함께 처리한 실험, 상승작용, 뇌 조직 효과 또는 정신질환 위험을 의미하지 않는다.

## 파일과 재현

- `../data/pubextra_coverage.csv`는 CAS–CID 재확인, 적격 여부와 물질별 사람 활성 행 수를 기록한다.
- `../data/pubextra_active_targets.csv`는 원자료에 가까운 활성 표적 행과 NCBI 사람 종 확인을 보존한다.
- `../data/pubextra_edges.csv`는 네트워크 결합용 물질–사람 유전자 간선이다.
- `../data/pubextra_pair_coverage.csv`는 48쌍의 양측 보완 여부와 공통 유전자 수다.
- `../skill/scripts/collection/pubextra.py`가 온라인 조회와 네 표 생성을 재현한다.

PubChem BioAssay는 서로 다른 assay 형식, 농도 범위, 확인 단계와 품질을 포함한다. `Active` 한 행만으로 생체 내 표적을 확정할 수 없고, 유전자별 독립 논문이나 작용 방향도 보장하지 않는다. 따라서 정신질환 연결은 별도의 사람 유전자–질환 근거와 결합하고, PubChem 간선은 실험 데이터베이스 보조층으로 표시해야 한다.
