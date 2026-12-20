# Windows · OMX 재현 환경

## 준비 순서

Windows x64의 로그인된 데스크톱 세션에서 PowerShell 5.1 또는 7을 사용한다. [OMX 공식 설치 안내](https://github.com/Yeachan-Heo/oh-my-codex)는 네이티브 Windows의 지원 범위가 제한적이라고 설명한다. 이 프로젝트는 Word 페이지 검사 때문에 Windows 데스크톱에서 실행한다. WSL, Docker, tmux, Git LFS, R, GPU, 별도의 DB 서버는 기본 보고서 작성에 필요하지 않다.

| 준비 항목 | 처리 방법 |
|---|---|
| 비공개 GitHub 저장소 | 열람 권한이 있는 본인 계정으로 Git에 인증한다. 권한은 설치 스크립트에서 부여할 수 없다. |
| Git, Node.js 20 이상과 npm, Python 3.12 x64 | `Install`이 [WinGet](https://learn.microsoft.com/windows/package-manager/winget/install)으로 없는 도구를 설치한다. Node.js LTS를 사용한다. |
| Codex CLI와 OMX | 설치된 명령을 우선 사용한다. 없으면 npm에서 `@openai/codex@0.179.0`과 `oh-my-codex@0.21.3`을 설치한다. 새 OMX에만 저장소 밖에서 `omx setup --scope user`를 실행해 사용자 구성을 준비한다. |
| Codex 계정 | [Codex CLI](https://developers.openai.com/codex/cli/)의 `codex login`과 `codex login status`로 확인한다. 회사·학교 정책에 따라 설치와 네트워크 사용 승인이 필요할 수 있다. |
| Upstage 계정 | [Upstage Console](https://console.upstage.ai/)에서 Solar Mini 4.5 사용 권한과 잔액을 확인한다. `Run`의 보안 입력 또는 현재 프로세스의 `UPSTAGE_API_KEY`를 사용한다. Git·Codex 로그인과 별도다. |
| Python 패키지 | [루트 requirements.txt](../../requirements.txt)에서 [직접 의존성](requirements.txt), [시각화 패키지](study/figure-requirements.txt), [Windows 고정 버전](windows-py312.lock)을 사용한다. 기본 경로는 `%LOCALAPPDATA%\DataMining-Solar\venv312`다. 전역 Python 패키지는 변경하지 않는다. |
| Word와 글꼴 | 라이선스가 있는 Microsoft Word 데스크톱을 설치·활성화하고 최초 실행 대화상자를 완료한다. Calibri 보통·굵게와 맑은 고딕을 준비한다. Word COM 등록은 사전 진단이며 실제 쪽 검사는 조판 뒤 실행한다. |
| 네트워크와 저장 공간 | GitHub, WinGet, npm, PyPI 및 패키지 다운로드, Codex와 `api.upstage.ai`에 HTTPS 연결이 필요하다. 설치용으로 2 GiB 이상, 반복 실행에는 4 GiB 이상 여유를 권장한다. 새 작성 시 프로젝트 근거와 작성 지침을 Upstage로 보낸다. |

## 1. 복제와 작업 경로

Git이 없으면 Microsoft Store의 앱 설치 관리자에서 WinGet을 준비하고 `winget install --exact --id Git.Git --source winget`을 실행한 후 터미널을 다시 연다. [Git for Windows](https://git-scm.com/downloads/win)로 설치해도 된다. 코드와 의존성을 검토한 뒤 신뢰하는 복제본에서 실행한다.

소유권 이전이 수락되기 전에는 아래 주소 대신 현재 저장소의 **Code → HTTPS** 주소를 사용한다. 비공개 저장소에 접근할 수 있는 계정이 필요하다.

```powershell
git clone https://github.com/Han-Seoyun/Data-Mining.git
Set-Location Data-Mining
powershell.exe -NoProfile -File .\skill\scripts\windows.ps1 -Mode Check
```

시스템 드라이브 공간이 부족하면 아래 예처럼 **저장소 밖**의 쓰기 가능한 폴더를 지정한다. 드라이브 문자는 PC에 맞춘다. 설치와 재현에 같은 설정을 사용한다. 지정하지 않으면 사용자 로컬 앱 데이터 경로가 기본값이다.

```powershell
$env:SOLAR_WORK_ROOT = 'D:\DataMining-work'
```

## 2. 설치와 오프라인 검사

[설정 스크립트](../scripts/windows.ps1)는 저장소 루트에서 실행한다. `Install`은 WinGet과 사용자 npm 환경에 도구를 설치할 수 있고 OMX 사용자 설정을 초기화할 수 있다. 기존 도구가 준비된 환경은 `Prepare`만 선택하면 된다. 기존 보고서를 교체하지 않는다.

```powershell
powershell.exe -NoProfile -File .\skill\scripts\windows.ps1 -Mode Install
codex login
powershell.exe -NoProfile -File .\skill\scripts\windows.ps1 -Mode Check
powershell.exe -NoProfile -File .\skill\scripts\windows.ps1 -Mode Verify
```

이미 로그인했다면 로그인 단계는 생략한다. 기존 OMX 설치 상태는 `omx.cmd doctor`로 점검할 수 있다. 사용자 설정을 처음 만들거나 복구할 때는 제출 저장소 밖에서 `omx.cmd setup --scope user`를 실행한다. 프로젝트의 `AGENTS.md`를 다른 템플릿으로 덮어쓰지 않는다.

| 모드 | 동작 |
|---|---|
| `Check` | 설치 경로, Node 버전 조건, Codex 로그인, API 키 존재 여부, Word 등록, 글꼴, 여유 공간 및 Python 모듈 확인. 인증값을 출력하지 않으며 잔액과 원격 호출 성공을 보장하지 않는다. |
| `Install` | 빠진 CLI와 Python을 설치한 후 `Prepare` 단계까지 수행 |
| `Prepare` | 외부 가상환경에 고정 패키지 설치 및 `pip check` 수행. API 키 없이 가능 |
| `Verify` | 동결한 DB 자료와 실험 결과, 도표, 작성·교정 입력의 오프라인 검사. 끝에 `Offline check passed`가 표시된다. |
| `Run` | 사용자가 OMX를 시작할 때 선택. [저장한 한국어 요청](contract/generation_record.json)의 `user_prompt`만 보내며 추가 작성 지시를 붙이지 않는다. |
| `Generate` | 이미 가동 중인 에이전트가 [독립 실행기](../scripts/reproduce.py)를 실행할 때 사용한다. 새 OMX 세션을 호출하지 않는다. |

## 3. 한 번만 생성하기

```powershell
powershell.exe -NoProfile -File .\skill\scripts\windows.ps1 -Mode Run
```

등록한 요청은 “이 저장소의 스킬을 읽고 보고서를 작성하라. 근거를 추적할 수 없는 결과는 추가하지 마라.”이다. 작성과 교정은 [Solar API 호출 코드](../scripts/solar.py)에서 `solar-mini-4-5`, 추론 `max`, 기본 최대 컨텍스트 512K로 고정한다. OMX는 실행을 담당한다. 기존 세션에 자연어로 지시할 경우에는 자식 프로세스에 Upstage 인증과 작업 경로가 전달되어야 한다. `Run`은 실행 프로세스에 필요한 환경변수 목록과 작업 경로, 네트워크 접근을 지정한다. 키를 프롬프트, 명령줄, 소스, Git, 로그에 붙여넣지 않는다. 인증 정보를 포함한 환경 전체를 출력하지 않는다.

## 4. 문제가 생겼을 때

- `Repository not found`가 나오면 먼저 계정의 비공개 저장소 권한을 확인한다. 액세스 토큰을 복제 URL에 붙이지 않는다.
- WinGet이 없거나 프로그램 설치가 제한되면 시스템 관리자가 위 도구를 준비한 후 `Prepare`를 실행한다. PowerShell 정책상 스크립트가 차단되면 허용된 터미널에서 [Python 실행 절차](RUN.md)를 사용한다.
- Python을 찾지 못하면 `py -3.12 --version`을 확인하거나 `DATAMINING_PYTHON312`에 64비트 Python 3.12 실행 파일을 지정한다. 다른 PC에서 가져온 가상환경을 복사하지 않는다. 충돌 시 새 외부 작업 폴더를 지정하고 `Prepare`를 다시 실행한다.
- API 키가 감지되지 않으면 새 터미널에서 `Run`의 보호된 입력을 사용한다. 인증 오류, 사용량 초과, 조직 네트워크 제한은 계정과 네트워크부터 확인한다. 키를 다른 사람과 공유하지 않는다.
- `app runtime provisioning service is unavailable` 메시지와 함께 명령 실행 전에 중단되면 데스크톱 앱 안의 중첩 세션에서 벗어나 새 Windows 터미널에서 독립 Codex CLI와 OMX를 실행한다. `Get-Command codex -All`로 실행 경로를 확인한다. [Windows 실행 환경](https://developers.openai.com/codex/windows/)의 조직 정책과 권한은 유지한다. 새 DOCX가 정확히 하나 생기지 않았다면 `Run`은 OMX가 정상 종료해도 종료 코드 3을 반환한다. 기존 작업 기록을 확인해 중복 요청을 피한다.
- Word 등록과 실제 COM 세션 연결은 별개다. 안쪽 세션에서 0x80070520이 발생하면 `Run`은 새 작업과 새 검토본이 각각 하나일 때 [기존 응답 복구](../scripts/external_word_replay.py)를 바깥 Windows 세션에서 한 번 시도한다. OMX가 0 또는 2로 종료돼도 마지막 시도의 오류·해시·출력 경로를 먼저 대조한다. 복구에는 Solar 요청과 API 키가 필요 없다. Word가 사용 가능하고 기존 응답 검증이 통과하면 같은 원고의 지면을 검사하고 승인된 파일 한 개만 반환한다. 기존에 있던 보고서는 보존한다.
- `Generate`만 직접 시작했거나 바깥 세션에서도 Word를 열지 못하면 검토본을 유지한다. Word가 열리는 계정에서 기존 실행과 같은 버전의 저장소로 [기존 실행의 페이지 검사 복구](RUN.md)를 따른다. 새 작성 요청을 보내지 않는다. 원고를 작성한 후 스킬이나 프롬프트가 바뀌었으면 기존 해시와 대조할 수 있는 원래 복제본을 사용한다.
- 실행 결과는 새 `report/*.docx`의 경로와 하네스 상태로 확인한다. `Review`는 검토용, `Partial`은 원고 일부 복구, `Error`는 원고 복구 불가를 뜻한다. OMX 종료 코드만으로 승인 여부를 판단하지 않는다. 저장소 밖의 원고·검사 기록에는 연구 내용이 있으므로 별도 보관한다.
