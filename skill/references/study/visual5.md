# 추가 분석의 그림·표 재현 규칙

[등록표](../../../experiment/provenance/charts5.json)의 source가 최종 PNG 경로, tables가 입력 CSV 경로, cols가 쓰는 열, rule이 필터와 집계, fn이 `skill/scripts/analysis/`의 모듈·함수다. 6개 도표 모두 Matplotlib Figure.suptitle로 맨 위에 제목을 둔다. DejaVu Sans, 흰 배경, 300 DPI로 고정한다. 원자료 교체와 검증은 분리한다.

| 키 | 크기 인치 | 데이터와 읽는 방법 |
|---|---|---|
| audit5_comparison | 9 × 4.55 | 후보 4쌍과 추가 비교 1쌍을 제품 수 내림차순, 동률은 기존 후보 우선으로 배열한다. 파란 제품 수와 녹색 공유 수를 구분한다. 0을 표시하며 미평가 행을 0으로 바꾸지 않는다. |
| audit5_bridge | 9 × 5.1 | CYP3A4 ID와 AOP 442의 일곱 사건을 두 영역으로 나눈다. 점선은 간접 시험 맥락, 화살표는 사건 순서다. 대사와 인지 결과 사이에 측정 근거가 없는 인과 화살표를 추가하지 않는다. |
| audit5_mental | 9 × 5.25 | CTD 단독의 두 질환 노드, 물질별 유전자 순으로 고정한다. 아래에는 확장 DB에서 유전자별 제거 후 남는 고유 질환 수를 같은 0~9 폭으로 표시한다. |
| net5_channel_pathway_sensitivity | 13.6 × 7.2 | NetworkX 원형 좌표, 양수 실험 채널 녹색, 기타 회색. 채널별 연결 수는 같은 척도다. 경로는 BH q와 p 오름차순, 동률 시 중복 유전자 수 내림차순으로 앞 5개를 선택한다. 막대는 명목 p의 음의 상용로그, 주석은 겹친 수와 q다. |
| h5_geo_contrasts | 11.5 × 7.5 | 뇌 9개·전혈 1개 대조별 전체 검정 BH <0.05 건수를 표시한다. Blues 색 농도만 log1p이며 숫자는 실제 건수다. 미측정 수는 tissue_denominators 표에서 별도 표시한다. |
| h5_nhanes_validation | 12 × 6.4 | Taylor #0072B2와 BRR #009E73의 95% 구간, 별도 패널에는 효과수정 항 #D55E00 및 3항 BH 결과를 표시한다. 패널별 단위, 0선과 축 범위를 확인한다. |

audit5 계열은 #142E46 본문, #006CA7 PBO, #B74B00 pyrethrins, #106E63 질환 및 교집합 색상을 쓴다. 그림에 보이는 제목·범례·수치는 작성 모델이 바꿀 수 없다. 그림과 표의 번호 및 설명은 각각 바로 아래에 10pt로 가운데 정렬한다. 짧은 표는 행을 함께 유지하고 Word 출력에서 축·범례·그림과 캡션의 쪽 번호를 확인한다.

## 재실행

기말고사 폴더에서 Python 3.12와 figure-requirements.txt에 지정된 패키지를 쓴다. 다음 명령은 모델 호출과 문서 생성이 없다.

```powershell
python -B -X utf8 skill/scripts/analysis/rebuild5.py --check
python -B -X utf8 -m unittest discover -s skill/scripts -p "test*.py"
```

전체 검사는 [작성 스킬의 check](../../references/RUN.md)를 쓴다. 첫 명령을 포함하므로 중복 실행할 필요가 없다. 임시 경로에서 audit5 → charts5 → net5_analyze → h5_analyze를 실행하고 고정 표와 그림을 대조한다. 새 입력으로 갱신하려면 원자료, 계산 규칙, 분석 메모와 출처 등록표를 먼저 검토한다. 과거 원자료를 덮어쓰지 않는다.

표 identifier_trail은 제목 충돌을 제외한 뒤 남은 출처에서 ChEMBL을 우선한 대표 예시다. tissue_denominators는 혈액 우울증과 해마 조현병의 집합별 분모를 비교한다. slope_modifiers는 3-PBA 두 배당 PHQ-9 기울기 차이와 Taylor 신뢰구간을 제시한다. ADHD 증상 수 연구의 10배 기준과 혼동하지 않는다.
