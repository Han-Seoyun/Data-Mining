# 수업용 성분 조합표와 분석 범위 대조

이 분석의 모집단은 `Insecticide_Ingredient_Combinations_Classroom.xlsx`의 `Ingredient Combinations` 시트에 있는 제품 사례 111건이다. 시트에서 사례 ID, 원본 열 위치, 성분명, 식별번호를 [원본 발췌](../data/classroom_occurrences.csv)에 보존했다. 농도별 위해성 평가나 개인 노출량 계산에는 사용하지 않는다. 원본 통합 문서 SHA-256은 `95fd098c1acdb7267dc0c59539a33830ce6a15ace2f8f0aa945c8e70c1d30d79`다. 재현에는 엑셀 원본이나 상위 폴더가 필요 없다.

| 대조 단계 | 단위와 결과 |
| --- | --- |
| 사례와 출현 | C-001부터 C-111까지 111건에서 성분 출현 178건. source_slot은 첫 성분 1, 둘째 성분 2, 계면활성제·유화제 3이다. |
| 성분 연결 | [대응표](tables/classroom_mapping.csv)의 사례 ID와 슬롯으로 원문에 연결한다. [성분 목록](../data/chemical_inventory.csv)의 사례와 표준명을 풀면 동일한 178건이다. 이름 원문 154건과 CAS 176건이 그대로 일치한다. |
| 예외 | C-044의 PBO는 식별번호 원문 18693을 보존하고 다른 사례의 동일 성분을 근거로 CAS 51-03-6을 사용했다. C-058의 공중합체는 원문에 식별번호 오류가 표시돼 CAS를 비워 뒀다. 오탈자·띄어쓰기·약어는 대응표에 원문과 분리했다. |
| 조합 | 사례 안에서 서로 다른 성분의 순서 없는 쌍을 만든다. 36종에서 가능한 630쌍 중 48쌍이 실제 등재됐고 [확장 비교표](tables/expanded_pairs.csv)와 집합이 일치한다. PBO + prallethrin은 C-077, C-078, C-079에서 보이고 PBO + pyrethrins는 8건이다. |

14주차 네트워크 복습 교안 12·18쪽에는 두 물질의 ClinPGx 검색 예시가 있다. `Substance Information for the Final Exam Project`라는 영문 제목과 이 조합표의 동일성은 확인되지 않았다. 별도 INCB 수업 안내는 통제물질을 교육용으로 제시한다. Yellow List 197행과 Green List 176행은 중복을 포함한 행 수다. 제공 대조표의 CAS 또는 PubChem CID가 이 프로젝트의 36개 성분과 직접 일치한 사례는 없었다. 별칭·염·제형까지 조사한 결과로 확대하지 않는다. 해당 목록에서 물질을 선택하라는 공지가 이 과제에도 필수라면 현재 범위로는 그 요건이 충족되지 않는다.
