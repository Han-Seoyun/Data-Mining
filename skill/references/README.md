# 데이터마이닝 기말 프로젝트

이 저장소는 살충제와 제품 성분의 동시 등재, 사람에게 보고된 증상, 분자 표적과 정신질환의 연관성을 비교한다. 증상 감시 대상으로 우선 검토할 조합과 공통 노드 수가 가장 많은 조합을 구분한다.

## GitHub 링크로 독립 재현하기

새 Windows PC에서는 [Windows·OMX 사전 설정](windows.md)을 따른다. 실행에 필요한 패키지와 도구를 [설정 스크립트](../scripts/windows.ps1)에서 확인하고 설치할 수 있다.

기본 작성자는 **Upstage Solar Mini 4.5 MAX**다. 모델 ID는 `solar-mini-4-5`, 추론은 `max`, 컨텍스트는 모델 최대 512K를 사용한다. 교수님이 허용한 모델 중 이 프로젝트에서 선택한 재현 설정이다. 글자 크기는 11pt, 참고문헌 포함 최대 20쪽으로 한정한다. 분량 목표는 없다.

기본 환경인 Oh-My-Codex(OMX)와 Codex는 루트의 `AGENTS.md`를 통해 [SKILL.md](../SKILL.md)를 읽는다. OpenCode는 루트의 `opencode.json`으로 같은 스킬을 불러온다. 다른 에이전트와 이미 실행 중인 세션에서도 저장소를 내려받은 직후 이 스킬을 직접 읽는다. 자연어로 보고서 작성을 요청받았을 때만 [독립 실행기](../scripts/reproduce.py)의 생성 모드를 사용한다. 실행기 안에서 Upstage 인증을 사용하며, API 환경변수가 없는 경우 같은 모델과 MAX 설정을 지원하는 인증된 OpenCode 연결을 사용한다. 기존 대화 모델로 본문을 작성하거나 교정하지 않는다.

[핵심 근거와 반례](science_contract.md)를 실제 작성 요청에 포함한다. 오류가 있으면 해당 위치만 Solar에 교정 요청한다. 문체 조언만으로 재요청하지 않는다. 세 입력 폴더만 받은 경우에도 [보고서 재현 의존성](requirements.txt)과 같은 스킬을 사용한다. 원자료 재수집은 별도 [선택적 수집 의존성](collection-requirements.txt)을 사용하며 보고서 재현의 전제 조건이 아니다.

재현을 요청받은 코딩 에이전트는 이 저장소를 새 작업 공간에 내려받는다. OMX와 Codex는 루트 `AGENTS.md`, OpenCode는 루트 `opencode.json`에서 [시작 스킬](../SKILL.md)로 연결된다. 자동 지침을 불러오지 못하면 이 스킬을 직접 읽는다. 웹 화면만 읽을 수 있다면 첨부 파일과 실행 도구의 접근 가능 여부를 확인한다. 전체 제출본에는 네 폴더가 있고 분석 및 작성 입력은 아래 세 폴더다. 기존 제출 문서와 실행 이력은 열지 않는다. 기존 결과와의 비교가 필요하다면 독립 작성이 끝난 뒤 진행한다.

| 위치 | 읽을 자료 |
|---|---|
| [data](../../data) | [DB 조회 이력](../../data/source_register.csv), [ClinPGx와 문헌](../../data/priority_pgx/sources.csv), [STRING 최초](../../data/priority_string/sources.csv)·[재조회](../../data/priority_string/resolved/sources.csv), [제품 원자료](../../data/chemical_inventory.csv), 원자료와 임상 연구 추출본 |
| [experiment](../../experiment) | [최종 조합과 반례](../../experiment/priority_review.md), [14주차 근거 대조](../../experiment/week14_review.md), [그림·표 근거 목록](../../experiment/display_sources.csv) |
| [skill](..) | [작성 규칙](authoring/course.md), [원고 작성·조판](author.md), [재현 절차](RUN.md) |
| `report/` | 출력 전용. 독립 작성 입력에서 제외하며 기존 DOCX를 덮어쓰지 않는다. |

에이전트는 사용자에게 명령 입력을 요구하지 않고 실행 환경과 인증 여부를 확인한다. 보고서 작성 요청이 있을 때만 지정된 작성 모델을 사용한다. [독립 실행 코드](../scripts/reproduce.py)는 저장소 위치를 자동으로 찾는다. 기본 실행은 분석 검증만 수행한다. 생성 시 새 작업 공간을 사용하고 기존 파일을 보존한다. 사용자가 점검만 요청한 경우에는 보고서를 생성하지 않는다.

## 결과를 확인하는 순서

[재선정 근거](../../experiment/priority_review.md)에서 PBO + prallethrin은 전체 공통 노드 기준 1/20위다. EPA·PubChem 동시 제외 시 permethrin + prallethrin이 1/12위다. PBO + pyrethrins는 별도의 증상 감시 후보다. [차트별 재현 조건](study/priority-replay.md)을 함께 확인한다.

1. [DB별 질문과 추출량](../../experiment/tables/db_questions.csv)에서 물질과 레코드의 단위를 확인한다. [연결 근거표](../../experiment/tables/priority_network_edges.csv)에서 물질 ID, 유전자, 단백질, 종, 측정 조건과 문헌을 추적한다.
2. [연결 지도](../../experiment/figures/priority_network.png)의 남색 실선은 DB 기록, 청록색 실선은 계산 결과, 주황색 점선은 연구 가설이다. 같은 문헌을 가리키는 경로를 각각 독립 실험으로 세지 않는다.
3. [공통 노드 민감도](../../experiment/tables/recheck_node_sensitivity.csv)와 [순위 그림](../../experiment/figures/priority_ranks.png)에서 48쌍의 분석 가능 여부, 원래 순위와 동일 모집단 순위를 확인한다. 질환 용어와 유전자는 서로 의존하므로 두 종류를 합친 순위는 탐색적으로 해석한다.
4. [시도와 개선](../../experiment/tables/analysis_corrections.csv), [사람 조직 대조](../../experiment/tables/priority_human.csv)와 [개인차 그림](../../experiment/figures/priority_human.png), [개인차](../../experiment/tables/h5_nhanes_modifiers.csv)를 점검한다. 근거가 부족한 조건은 결측으로 남긴다.
5. 영문 보고서에는 DB별 추출 정보, 연결 방법, 최종 조합과 판단 이유, 공신력 있는 외부 근거가 있어야 한다. 재현 판정은 조합과 순위, 지지·반례의 방향, 핵심 결론 및 분모의 일관성을 기준으로 한다.

## 실행 조건과 산출물

검증 환경은 Python 3.12와 [의존성 목록](requirements.txt)을 사용한다. 분석 재계산은 고정 파일로 진행한다. 새 원고 작성에는 인증된 작성 모델 연결이 필요하며 최종 지면 확인에는 Windows의 Word와 Calibri가 필요하다. 인증 정보는 저장소에 넣지 않는다. GitHub 링크만으로 외부 서비스 권한이 제공되지는 않는다.

영문 DOCX는 본문 11pt, 참고문헌 포함 최대 20쪽이다. 참고문헌 제목과 항목, 링크도 모두 11pt다. 실행기는 report/에 새 이름으로 승인본 한 개를 반환한다. 자동 승인에 실패해도 출처 세션과 조판 파일의 무결성이 확인되면 검토용 한 개를 _Review.docx로 구분해 반환한다. 제출 전에는 해당 실행의 미해결 사유를 확인한다. 세 폴더의 독립 분석 검증과 실제 신규 원고의 검증은 별개다.
