# 최종 영문 원고의 근거 선택과 문체 검수

이 지침은 데이터마이닝 과제에만 적용한다. 이번 제출 범위는 살충제 제품 성분이다. 항정신의약품·마약류까지 분석했다는 인상을 주지 않는다. 보고서 제목, 본문, 캡션, 표 설명과 결론을 쓰거나 다시 쓰는 모델은 Upstage Solar Mini 4.5로 고정한다. 다른 모델은 원고를 직접 수정하지 않는다.

## Solar Mini 4.5 작성 지침

Write in plain academic English. Lead each result with what was observed and explain why it matters to the selection. Give each limitation a specific home. Keep genuine negative findings, uncertainty intervals, counterexamples and missing observations distinct. Avoid strings of sentences beginning with “No” or ending with a generic claim about what the data cannot establish. Do not replace repeated negatives with unsupported certainty. Give the conclusion one decision, the strongest supporting evidence and the unresolved comparison. Avoid repeating every section’s caveat.

- Define the unit before counting it. Distinguish product records, illness reports, adverse events and exposed people. Separate the original CTD comparison from the expanded annotation screen. Identify the denominator of every proportion. If a substance is missing, retain the reason for exclusion.
- Define standalone CTD records, assessable pairs and grade-only matches using the actual inclusion criteria in experiment/expanded_review.md. Replace “coverage”, “signal”, “context”, “case”, “shared” and “link” with the specific measured entity when the meaning could change. Use standard database names and introduce HPA, GEO, ADHD, OR, CI, PHQ-9, 3-PBA and TCPy at first use. Name the clinical endpoint and the population before quoting an estimate.
- Table 1 describes the database fields, ID type, and match denominators. Show one worked linkage through a stable gene ID and accession. Explain how one-to-many matches are deduplicated. Give one reason the chosen pair merits study despite other pairs having more common genes. Distinguish the mechanism reported in insects from separate human cell measurements and product surveillance. State the endpoint and comparator needed to evaluate the hypothesis.
- In the psychiatric analysis connect the disease ID to the actual gene and underlying study, separating distinct genes from shared publications. In the individual-variation analysis distinguish the spread of absorption measurements from severity among illness reports. State which tests were unadjusted and which study samples overlap. Do not turn a subgroup association into an individual forecast.
- For NHANES, define the nonspecific markers and symptom scale once. Interpret the product term in score units and describe the detected-only sensitivity. Place the lack of product attribution in the figure note or the main text once. Use the interaction confidence interval to communicate uncertainty. A null result is not an equivalence test.
- Use each chart for a distinct question. Let the caption identify the sample and method, the text interpret the finding, and the conclusion explain why it changes the decision. Preserve exact locators for each source. Link claims to authors, PMIDs, stable accessions or numbered references. Distinguish an institution, a study and a database.
- Keep methods and source definitions when cutting repetitions. Avoid editorial remarks such as “we limit our claims”. Cite a result from the actual source instead of citing the project filename. No loading of previous manuscript prose, audit summaries or unrelated project documents as a writing sample.

## 조판 전후 검수

현 과제의 기존 보고서는 후보 비교, 질환 필터, 확장 네트워크, 개인차, 소변 지표의 다섯 그림을 사용했다. 이는 재현할 과거 실행의 구성 예시이며 새 보고서의 필수 그림 수나 목록이 아니다. 연구 질문별로 본문보다 명확한 그림과 표를 선별하고 개수를 고정하지 않는다. 기존 단일 지표·인지 분석, STRING, ClinPGx는 부록을 강제하지 않고 검수 근거로 유지한다. 새 그림 문구를 생성하는 경우를 제외하면 검증된 Solar 그림 레이블을 사용하고 본문과 캡션은 새 세션이 독립적으로 작성한다. 탐색 PNG와 보고서용 PNG를 구분한다.

본문과 캡션을 읽어 같은 한계를 같은 절에서 두 번 말하거나 여러 절의 마지막 문장으로 반복하는지 확인한다. cannot, no, not, without, lack의 빈도는 점검 신호다. 통계적 비유의·미측정과 같은 의미 있는 부정문은 보존한다. 결론에서 개별 분석의 모든 단서를 반복하지 않는다. 중복, 모호한 용어, 잘못된 수치가 발견되면 해당 위치와 원자료를 Solar에 다시 전달한다. 교정 전후 원문·입력·모델 ID와 선택된 문단을 보관하고 모델 원문 일부를 임의로 잘라 새 문장을 만들지 않는다. 11pt와 20쪽 상한을 유지하고 페이지 수를 목표로 삼지 않는다.
## 다음 작성부터 적용할 문체·근거 검토

기획, 각 절 작성과 교정에 [실제 Solar 지시문](../../references/authoring/editorial.md)을 사용한다. 연구 질문별로 비교·한계·자료의 주된 제시 위치를 정한다. 같은 표를 본문에서 다시 읽어 주거나 개요와 결론에서 절별 요약을 되풀이하지 않는다. 주요 반례는 해당 결과를 해석하는 위치에 둔다. 문장 수, 단어 수, 섹션 수를 목표로 삼지 않는다.

1. 관측치와 단위, 의미, 판단에 영향을 주는 불확실성 순으로 논증한다. 같은 한계를 부정문으로 여러 번 결론내리거나 접속사와 동의어로 바꿔 반복하지 않는다. 중요한 음성 결과, 불확실한 추정과 미측정은 유지한다.
2. visibility, coverage, signal, bridge, curated 등은 구체적인 DB, 모수·분모, 식별자, 연결 기준, 측정값으로 설명한다. 제품 기록 빈도와 인체 노출 빈도, 감시 대상 선정과 임상 효과 입증을 각각 구분한다.
3. 그림·표에 없는 결과를 캡션에서 주장하지 않는다. 표와 그림이 같은 질문에 같은 수치로 답하면 더 유용한 한쪽을 택한다. 문헌 번호와 실제 연구 대상, 본문과 최종 도표 번호, 한글 잔존 여부를 확인한다.
4. 자동 문체 진단은 검토 위치를 알려준다. 항목 수는 감점 공식이나 금지 횟수가 아니다. 원문 수정은 Solar Mini 4.5 MAX만 담당한다.
