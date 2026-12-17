# 2026-12-16 재현 검증 기록

Windows Python 3.12에서 data, experiment, skill만 임시 경로에 복사했다. 외부에 있는 기존 report와 Solar 작업 기록을 복사하지 않았다. 다음 두 검사를 실행했다.

- python -B -X utf8 skill/scripts/pipeline.py check audit
- python -B -X utf8 -m unittest discover -s skill/scripts

check 종료 코드 0. [고정 해시 목록](freeze5.json) 186개 항목과 신규 분석 재생성 결과 36개 일치. 신규 표 30개와 그림 6개를 포함한다. 기존 검증 결과 errors는 빈 배열이다. 차트 20개를 작업 경로에서 확인했다. 신규 분석의 수치 비교는 [rebuild5.py](../../skill/scripts/analysis/rebuild5.py)의 정책을 사용했다.

작성 직전 프롬프트와 표를 독립 경로에서 구성했다. 41개 고정 출처, 20개 그림 후보, 7개 표 후보를 확인했다. 오프라인 단위 시험 21개가 통과했다. 세션 생성 실패 시험에는 모의 응답을 사용했다. 복사한 폴더의 DOCX는 0개다.

기존 04번 보고서의 확인된 SHA-256은 56eaa153b5eb9f149ebefffaef85fb18e80859c96919f739c49a0d10d94ff6e3이다. 이번 검증에는 실제 Solar 요청, 새 보고서 작성, 새 문서의 Word 페이지 검사, 기존 보고서와 새 문서의 결론 비교가 포함되지 않았다. 분석 재생성 검증과 새 원고의 일치 검증을 구분한다.
