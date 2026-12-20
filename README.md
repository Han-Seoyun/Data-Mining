# Data Mining · 살충제 성분 조합 분석

저장된 데이터와 실험 결과로 신경독성 상호작용 연구 후보를 비교하는 프로젝트다. **Oh-My-Codex(OMX)** 가 실행을 관리하고 **Upstage Solar Mini 4.5 MAX** 가 영문 원고와 교정을 전담한다. 이전 보고서는 입력에서 제외한다.

## Windows에서 처음 실행할 때

비공개 저장소를 읽을 수 있는 GitHub 계정으로 복제한다. Git이 없는 PC의 설치 방법과 다른 드라이브를 쓰는 방법은 [Windows 사전 설정](skill/references/windows.md)에 있다.

소유권 이전이 수락되기 전에는 아래 주소 대신 현재 저장소의 **Code → HTTPS** 주소를 사용한다. 비공개 저장소에 접근할 수 있는 계정이 필요하다.

```powershell
git clone https://github.com/Han-Seoyun/Data-Mining.git
Set-Location Data-Mining
powershell.exe -NoProfile -File .\skill\scripts\windows.ps1 -Mode Check
```

1. 처음 설치할 때는 아래 `Install`을 실행한다. 없는 Git·Node.js·Python·Codex·OMX를 설치하고 저장소 밖에 Python 가상환경을 준비한다. 도구가 모두 있다면 `Install` 대신 `Prepare`로 Python 패키지만 준비할 수 있다.
2. Codex에 아직 로그인하지 않았다면 `codex login`으로 로그인한다. Windows 데스크톱 Word를 열어 활성화하고 Calibri와 맑은 고딕을 확인한다.
3. `Verify`로 저장된 자료와 작성 입력을 점검한다. 여기까지는 Solar에 원고를 요청하지 않는다.

```powershell
powershell.exe -NoProfile -File .\skill\scripts\windows.ps1 -Mode Install
powershell.exe -NoProfile -File .\skill\scripts\windows.ps1 -Mode Verify
```

## Python 패키지만 직접 설치할 때

권장 경로는 위의 `Install` 또는 `Prepare`다. 이미 Git, Node.js, Codex CLI와 OMX를 갖춘 Windows x64 PC에서는 다음 명령으로 같은 Python 3.12 환경을 준비할 수 있다. 복제한 저장소 루트에서 실행한다.

```powershell
if (-not $env:SOLAR_WORK_ROOT) { $env:SOLAR_WORK_ROOT = Join-Path $env:LOCALAPPDATA 'DataMining-Solar' }
$venv = Join-Path $env:SOLAR_WORK_ROOT 'venv312'
py -3.12 -m venv $venv
$python = Join-Path $venv 'Scripts\python.exe'
& $python -m pip install -r .\requirements.txt
& $python -m pip check
powershell.exe -NoProfile -File .\skill\scripts\windows.ps1 -Mode Verify
```

[requirements.txt](requirements.txt)는 그림 생성·DOCX 조판·Word 검사에 필요한 Python 라이브러리를 기존 설치 스크립트와 같은 버전으로 설치한다. 저장된 자료를 이용하므로 DB 재수집용 패키지는 필요 없다. Word 데스크톱과 글꼴은 별도로 준비한다. `Verify`는 원고를 요청하지 않는다. 실제 작성에는 Codex 로그인과 Upstage 접근 권한이 필요하다. API 키는 파일에 저장하거나 커밋하지 않는다.

## 보고서 작성

다음 명령은 [등록된 요청](skill/references/contract/generation_record.json)을 그대로 OMX에 전달한다. Upstage 인증값이 없으면 비공개 입력창이 열린다. 본인 계정의 모델 사용료가 발생할 수 있다.

```powershell
powershell.exe -NoProfile -File .\skill\scripts\windows.ps1 -Mode Run
```

이미 인증된 OMX 에이전트에서 저장소를 열었다면 아래 문장만 전달해도 된다. 두 경로 중 하나만 사용한다.

> 이 저장소의 스킬을 읽고 보고서를 작성하라. 근거를 추적할 수 없는 결과는 추가하지 마라.

새 파일은 `report/`에 기존 파일과 다른 이름으로 저장된다. `Review`, `Partial`, `Error`는 검증을 마친 제출본과 구분한다. 원고를 새로 쓰기 전에 [상태별 복구 방법](skill/references/RUN.md)을 확인한다.

| 경로 | 역할 |
|---|---|
| [skill](skill/SKILL.md) | 작성 규칙, 실행 코드, 근거 목록과 문서 서식 |
| [data](data/) | 데이터베이스 추출 자료 |
| [experiment](experiment/) | 실험표, 검증 자료와 시각화 원본 |
| [report](report/) | 생성된 DOCX 보관 |

[환경 설정과 장애 해결](skill/references/windows.md) · [프로젝트 안내](skill/references/README.md) · [고정 패키지](skill/references/windows-py312.lock)
