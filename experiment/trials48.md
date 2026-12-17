# 48개 조합의 ClinicalTrials.gov 사람 연구 점검

## 질문과 방법

2026-12-15에 `tables/case_pair_shared_evidence.csv`의 48쌍, 34개 고유 물질을 ClinicalTrials.gov API v2에서 모두 검색했다. 물질명은 따옴표로 묶어 조회했고, API의 어간 확장 때문에 생기는 `pyrethrin`→`pyrethroid` 오탐을 막기 위해 제출자가 작성한 protocol/results JSON에 검색 문구가 실제로 존재하는 레코드만 남겼다. 자동 생성된 MeSH browse 항목은 물질 존재 증거에서 제외했다.

오일·계면활성제와 일부 이성질체는 `trials48.py`의 제한된 별칭표를 함께 사용했다. 모든 조회 문구와 결과 건수는 `data/trials48_query_audit.csv`에 보존했다. 물질마다 레지스트리 검색 민감도가 다르므로 검색 건수는 임상 근거 점수가 아니다.

쌍별로 두 검색 결과의 NCT ID 교집합을 계산하고, 하나의 intervention 객체 안에 두 물질명이 함께 있는 경우를 더 엄격한 `same_intervention`으로 분리했다. PBO–피레트린류는 이전에 DailyMed로 확인한 제품명 후속 조회 두 건도 별도 열에 유지했다. 현재 라벨을 과거 시험 제형의 직접 증거로 취급하지 않았다.

## 결과

| 조합 | 동일 등록문서 | 같은 intervention 객체 | 확인된 사람 연구 맥락 | 중추신경·정신 종말점 |
|---|---:|---:|---|---|
| Deltamethrin + PBO | 2 | 2 | 말라리아 예방용 LLIN 배정, NCT04157894·NCT04566510 | 없음 |
| PBO + Pyrethrins | 1 | 0 | NCT07191457의 Walgreens 머릿니 샴푸 설명에 두 성분과 농도가 함께 명시됨 | 없음. 국소 이상감각 모니터링만 계획 |
| PBO + Pyrethrins, 제품명 후속 | 2 | 해당 없음 | RID 비교군, NCT01803581·NCT03617926 | NCT03617926의 국소 이상감각 0/35, 중추검사 없음 |
| 나머지 46쌍 | 0 | 0 | 두 물질을 함께 명시한 등록시험 없음 | 평가 가능한 직접 자료 없음 |

NCT04157894의 정신 관련 자동 플래그는 모기장 사용 행동을 다룬 문구에서 발생했다. 정신건강 평가가 아니다. NCT04566510은 deltamethrin + PBO의 PermaNet 3.0 군을 명시하지만 말라리아 발생과 모기장 사용을 평가한다. 따라서 Deltamethrin + PBO는 현재 48쌍 중 등록시험에서 공동 사용이 가장 명시적인 조합이지만, 사람 신경독성 또는 정신질환에 더 직접적인 조합이라는 뜻은 아니다.

NCT07191457에서는 두 성분이 brief summary와 제품 설명에 함께 쓰였지만 intervention 객체에는 제품명만 적혔다. 자동 `same_intervention` 값 0은 이 필드 차이를 반영한다. 등록문서 수동 판독에서는 동일 제품 설명으로 분류했다.

## 선정에 주는 의미

ClinicalTrials.gov만 기준으로 보면 사람 신경독성·정신건강 종말점을 직접 측정한 조합은 48쌍 중 0개다. 그러므로 등록시험 자료는 기존 후보의 사람 사용 맥락과 근거 공백을 확인하는 데 사용한다. 공동 노출과 신경·정신 종말점을 같은 참가자에게서 측정한 근거로 올려서 네트워크 점수를 부여하면 안 된다.

Deltamethrin + PBO는 두 개의 큰 말라리아 연구에서 같은 모기장 개입으로 확인돼 제품 공동 사용 직접성은 PBO + Pyrethrins보다 높다. PBO + Pyrethrins는 머릿니 제품을 통한 직접 피부 적용과 국소 감각 모니터링이라는 장점이 있다. 어느 쪽도 중추신경·정신질환 결과가 없으므로 최종 후보 비교에서는 별도의 `human joint-use context`로만 기록하고, `human neuropsychiatric endpoint` 점수는 모두 0으로 둔다.

## 재실행

```powershell
python -B -X utf8 skill/scripts/collection/trials48.py `
  --pairs experiment/tables/case_pair_shared_evidence.csv `
  --curated data/human_trials.csv `
  --out data
```

생성 파일은 `data/trials48_query_audit.csv`, `data/trials48_pair_screen.csv`, `data/trials48_shared_studies.csv`다. 검색 결과는 레지스트리 갱신에 따라 달라질 수 있으므로 조회일을 새로 기록하고 기존 고정본과 차이를 검토한다.
