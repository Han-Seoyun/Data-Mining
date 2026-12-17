# 데이터마이닝 근거 통합 보고서

`../common/overview.md`의 공통 규칙과 함께 적용한다. 기존 펜타닐 분석의 근거를 해석할 때만 적용한다. 현재 과제의 필수 항목과 공통 중복 금지 규칙을 우선한다.


## Objective

Write an English DOCX report using current course requirements and relevant project-wide analyses, within 20 pages. Do not create a PDF deliverable. Choose the shortest sufficient presentation. This historical profile does not determine the current research question or impose a minimum word count.

## Authoritative inputs

Read these before writing:

1. `config/project.json`
2. `data/processed/compound_identity.csv`
3. `data/processed/database_collection_summary.csv`
4. `experiment/key_results.json`
5. all CSV files in `experiment/tables/`
6. `data/processed/literature_metadata.csv`
7. `report/references.bib`
8. `logs/source_manifest.csv`

Select figures or tables by analytical question and the common single-presentation rule. Historical figures 1, 2, 3 and 6 are available evidence assets. Choose one representation for matched binding results. Use Markdown image syntax and traceable paths for selected figures.

## Historical structure

The previous report used this order. Reorganize it around the current mandatory course questions and selected mixture analysis:

1. Title and a concise abstract
2. Research question and safety scope
3. Data sources and reproducible methods
4. Identity and structure validation
5. Chemical-first results
6. Endpoint-first results
7. Mechanistic evidence for toxicity and reversal
8. Counterevidence, individual variation, and psychiatric context
9. Limitations and reproducibility
10. Conclusion
11. References

## Evidence discipline

- Describe GSE240457 as human and opioid-overdose associated, but not fentanyl-specific and not a direct respiratory-depression experiment.
- Report that eight unique Reactome opioid-signalling genes overlap the prespecified selected DEG set. Do not call this enrichment, synergy, validation, or causality.
- State explicitly that OPRM1 is absent from the supplied selected DEG rows if the table shows that result.
- Retain the beta-arrestin-2 knockout result as a genuine counterexample to a simple arrestin-necessity claim.
- The human rs1799971 association concerns analgesic response in one post-caesarean cohort and did not establish adverse-reaction differences or overdose prediction.
- Open Targets psychiatric association scores are heterogeneous evidence summaries, not causal effects.

## Exact anchors that must appear

- Fentanyl: INCB `NF 001`, `Schedule I`, original PDF page `5`, CAS `437-38-7`, PubChem `CID 3345`, retrieval date `2026-11-02`.
- Identity: confirmed for the free-base graph; salt forms are separate records.
- Target: OPRM1 / UniProt `P35372` / ChEMBL `CHEMBL233`; structure `PDB 8EF5`.
- Comparator: naloxone, PubChem `CID 5284596`.
- Chemical-first and endpoint-first paths must both be described, including their explicit join keys.
- Present selected matched-assay pChEMBL/IC50 values once in the chosen table or figure, with precision from `experiment/key_results.json`, with the assay IDs and the non-clinical caveat.
- Report the human crossover sample sizes and outcome nuance exactly as recorded in the evidence ledger.
- Report retrieval date and explain SHA-256 source freezing.

## Citations

Use author–year citations matching `report/references.bib`. Follow the shared citation rules in the common `../common/overview.md`.

## Safety and forbidden content

Do not provide operational dosing, administration, purchasing, synthesis, handling, self-experimentation, or toxicity-enhancing combination advice. Do not suggest new antidotes. Naloxone may be described only as an evidence-supported antagonist comparator, not as individualized treatment guidance. Include a visible statement that the report is not for clinical or emergency decision-making.

When describing the human crossover study, report only the qualitative evidence-ledger result (ventilation improved rapidly; carbon-dioxide recovery was delayed and endpoint-dependent), the model limitation, and the groups of 12 opioid-naive and 18 daily opioid users. Do not report administered mass, time-to-effect values, alternative antagonist candidates, or subgroup response counts.


## Generation review rules

Check species in every section, including the abstract. The Oprm1 knockout experiment is a mouse experiment. Human OPRM1 structure and human crossover observations must retain their own species and study designs.

Report only filenames and hashes explicitly present in the supplied manifest or input inventory. Quote table values with their recorded precision, or state an explicit rounding rule. For cell-type summaries, distinguish selected DEG rows, overlap rows, and unique genes. Check every numeric summary against its source CSV.

Apply the shared single-presentation rule throughout and keep the narrative as short as required explanations allow. Explain methods and reproducibility once each, reserve the conclusion for a short answer to the research question, and avoid restating all numeric results in the abstract, results, limitations, and conclusion. Number displayed tables consecutively. Include only references cited in the text. In the process table, distinguish an observed error from a known limitation and use “Not recorded” for undocumented historical mistakes. Re-read the completed table before claiming that a particular phrase appears in it.

Before accepting a draft, verify the direction of every affinity comparison. At DOR/OPRD1 in CHEMBL750412, naloxone has higher pChEMBL (6.82 versus 6.37) and lower IC50 (151.0 versus 431.0 nM) than fentanyl. Higher pChEMBL and lower IC50 indicate stronger binding within the matched assay. Keep the human crossover interpretation confined to rapid ventilation improvement, delayed endpoint-dependent carbon-dioxide recovery, groups of 12 and 18, and the controlled-model limitation. Avoid introducing a general claim of reversal inefficacy. Check that selected figures are embedded correctly and do not duplicate a table or narrative list.

When constructing the writing input, provide bibliographic metadata and the evidence-ledger summaries. Preserve full abstracts in the source archive, and omit trial-procedure detail from the writing input when the approved qualitative summary already covers the claim. Validate the final narrative before accepting it: reject human time-to-effect values, administration sequences, subgroup recovery counts, unsupported graph descriptions, missing captions, and repeated numerical results. Use standard ASCII hyphens and spaces in identifiers, dates and required anchor phrases so they remain searchable. Describe only the nodes and edges actually present in the supplied network table.

The literature metadata contains eight selected PMIDs. Count the supplied rows before reporting the literature count. Include a matching reference for every in-text citation, including Kliewer et al. (2020) for the beta-arrestin-2 counterevidence. Image captions alone do not embed figures: include literal Markdown image links for the figures actually selected.
