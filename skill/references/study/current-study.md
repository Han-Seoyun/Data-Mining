# 감시 후보의 초기 분석 이력

최종 조합과 작성 절차는 [현재 스킬](../../SKILL.md)과 [재평가](../../../experiment/priority_review.md)를 적용한다. 아래 기록은 과거 분석의 범위를 설명한다.

현재 저장 입력은 독립 재현용 분석 준비 상태를 오프라인으로 검증한다. 새 보고서의 작성자·DOCX 지면·독립 결론 상태는 작성 요청 뒤에만 평가한다. 작성 요청이 들어온 뒤에만 Solar Mini 4.5 MAX로 영문 원고와 캡션을 작성한다. 다른 모델의 문장을 제출 원문으로 쓰지 않는다. 과거 실행의 요청·답변은 입력에서 제외한다.

## 근거를 읽는 순서

1. [과제 원문](../contract/assignment.md)과 [프로젝트 계약](../contract/project.json)을 읽고 [후보 검토](../../../experiment/candidate_review.md)와 [포괄성 검토](../../../experiment/coverage_review.md)를 대조한다. 초기 analysis_log.md와 내용이 다르면 현재 CSV에서 재계산한 값과 문헌표를 우선한다. 입력에 접근하지 못하면 필요한 경로를 명시한다.
2. data/source_register.csv에서 정제 추출과 파생 계산을 나눈다. tables/join_audit.csv에서 키, 일대다 확장, 누락을 확인한다. 이하 tables는 experiment/tables를 뜻한다. 36종 중 분석 기록이 있는 21종과 없는 15종을 구별한다. 48쌍 중 양쪽 단독 CTD 기록이 있는 7쌍만 질환 교집합 비교가 가능하다. 나머지 공란은 0이 아니다. INCB 약물군은 분석 범위 밖이다.
3. candidate_assessment.csv와 literature_evidence.csv를 근거 ID로 연결한다. 네 후보를 고른 이유와 PBO + pyrethrins를 연구 사례로 선정한 이유를 구별한다. L1은 곤충에 한정한다. L2의 낮은 위험 해석과 L4의 관찰 연관은 대상과 결과 지표가 다르다. L6은 다른 혼합물의 상가 사례다. 사람의 혼합 신경독성 상승이나 위험 순위를 판정하지 않는다.
4. audit_pair_diseases.csv와 audit_mental_unique_links.csv로 넓은 기준 5개에서 제한 기준 2개로 줄어든 이유를 설명한다. D000067877과 D012559는 서로 다른 유전자를 거쳐 이어진다. PMID 35663546 중복을 제거하면 전자의 근거가 한 연구에 의존한다. 질환 쪽 PMID를 물질의 직접 근거로 인용하지 않는다.
5. human_observations.csv는 문헌에서 추출한 요약값이다. L3의 전완부 흡수 오차는 SD다. L5의 407건은 여러 제품의 신고 사례이며 이력별 중복이 가능하다. p=0.035는 기존 건강 상태 유무와 중증도의 관계에만 적용한다. 개인 위험도, 특정 조합의 이상반응 발생률, 유전형 효과를 추정하지 않는다. audit_variability_context.csv는 탐색용이다.

## 지면과 표현

영어로 명료하게 작성한다. 본문은 11pt로 고정한다. 표·그림·참고문헌 포함 20쪽은 상한이며 단어 수, 문단 수, 섹션 수와 절별 문장 수는 고정하지 않는다. 관련 절은 같은 지면에 배치하고, 가산점 기준에 따라 비교표나 관계 그림이 긴 설명보다 명확할 때 사용한다. 각 결과의 의미와 해석에 영향을 주는 한계는 충분히 논증하되 같은 설명을 반복하지 않는다. 표에는 그림에 없는 출처·종·종말점·반례를 싣는다. DB 연결 과정은 키와 매칭 분모가 드러나는 표나 관계도로 제시한다.

그림 배치는 figure-selection을 따른다. 영문 본문에 [FIGURE: 파일명]을 삽입하고, 확정한 영문 캡션과 출처를 바로 아래 배치한다. 참고문헌은 literature_evidence.csv와 data/pair_human_review.csv의 실제 URL 또는 PMID에 대응시킨다. 확인하지 않은 서지정보는 만들지 않는다. 별도 검수용으로 주장별 파일·열·문헌 ID를 남기고 본문에는 실행 로그와 로컬 경로를 싣지 않는다.

## 사람 근거 우선 적용
experiment/human_evidence.md, clinical_trials.md, brain_context.md와 해당 CSV를 읽는다. 임상 결과→사람 뇌와 전혈→단백질 경로 순으로 근거 한계를 밝힌다. 별도 NHANES 분석은 합성 피레스로이드 노출 맥락으로만 표시한다. PBO·천연 피레트린류 노출로 대체하지 않는다. 공변량과 효과 단위는 본문에서 설명하고 단일 지표 분석·동시 구간·인지검사·STRING·ClinPGx 자료는 대조용으로 남긴다. PHQ-9은 증상 척도다. 기존 실행은 joint_markers.png를 대표 그림으로 사용했지만 새 구성에서는 연구 질문과 현재 근거에 맞춰 재선정한다.


## 48-pair reassessment

Read experiment/network48_review.md, trials48.md, papers48.md and tables/network48.csv first for the latest comparison. Reassess the recorded selection against the other candidates and identify what the surveillance data measure. CDC recorded neurological symptoms in 34 of 94 illness cases. There is no exposed denominator. Keep the deltamethrin + PBO event comparison separate. No pair qualifies for a causal psychiatric claim. Distinguish 41 unassessable CTD comparisons from zero overlap. Consider network48.png if it clarifies the sensitivity analysis. Never infer a clinical interaction from shared annotations.

Read experiment/expanded_review.md for the broader screen. Preserve CTD-only 7/48 separately from 20/48 after expansion. Do not count 15 grade-only comparisons. The existing report used mental_overview.png and checked mental_network.png separately because their inclusion rules differ. A new report may select either, both or neither when the research question and inclusion criteria justify it. These are association graphs, not clinical effect estimates.

Read experiment/human_joint.md, psych_studies.md and reaction_studies.md with the corresponding data/human CSVs. Distinguish acute reports, psychiatric outcomes, tissue RNA and separate assay annotations. The NHANES product term concerns two nonspecific markers and cannot test PBO plus pyrethrins. The existing report used joint_markers.png for the two-marker analysis; retain, replace or omit it according to the new report's research question. Keep the 20-page ceiling and 11 pt body.
