# 데이터마이닝 재현 하네스

[시작 스킬](../../SKILL.md)에서 [독립 실행기](../../scripts/reproduce.py)로 진입한다. 기본 검사는 원고를 만들지 않는다. 명시적인 작성 요청 시에만 실행기가 [검증·작성 파이프라인](../../scripts/pipeline.py)을 새 작업 경로에서 실행한다. 자료 계산과 도표 검증이 끝나면 [완결 원고 처리](../../scripts/complete_run.py)가 Solar 응답을 검증하고 조판한다.

| 순서 | 적용 스킬 | 완료 근거 |
|---|---|---|
| 1 | data-evidence.md | 출처/정체성 검토와 고정 입력 |
| 2 | evidence-integration.md | 조인 감사, edge, 분석 표 |
| 3 | mixture-assessment.md | 후보별 기전·반례·근거표 |
| 4 | figure-selection.md | 선택 이유와 그림/표 |
| 5 | ../author.md | Solar 원문과 DOCX |
| 6 | reproduction-review.md | 재조판/새 세션 비교 및 페이지 검수 |

[실행 상태와 복구](../RUN.md)에 따라 검토본과 승인본을 구분한다. 작업 경로는 프로젝트 밖에 두고 승인본을 report에 새 이름으로 반환한다. 승인본이 없으면 무결성을 확인한 검토본 한 개만 _Review.docx로 반환한다. 구형 harness.py는 이전 입력 묶음의 점검용이며 새 보고서 재현에서는 사용하지 않는다.
