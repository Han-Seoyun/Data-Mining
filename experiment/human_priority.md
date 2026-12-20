# Human-context comparison of three priority pairs

## Question

Does the pair with the largest molecular shared-node count also have the strongest direct human evidence, psychiatric expression support, and exact ClinPGx coverage?

## Reproduction

Run `python -B skill/scripts/analysis/human_priority.py` from the project root. The script reads only fixed project extracts and writes three CSV files and one Matplotlib figure.

| Output | Purpose |
|---|---|
| `experiment/tables/priority_human.csv` | Pair-level evidence layers and coverage states |
| `experiment/tables/priority_human_geo.csv` | Pair-specific shared genes retested from the complete saved GEO matrices |
| `experiment/tables/priority_pgx.csv` | Exact name and variant lookups with a separate drug-study example |
| `experiment/figures/priority_human.png` | Three panels for human disease evidence, NHANES slope differences and heterogeneity of the marker product coefficient with 95% intervals |

## Inputs and fields

| Input | Fields used | Role |
|---|---|---|
| `experiment/tables/week14_nodes.csv` | a, b, scenario, evaluable, genes, mental_ids, gene_ids | Molecular shared nodes in the all-source scenario |
| `experiment/tables/audit_pair_diseases.csv` | chemical_a, chemical_b, strict_shared_count, strict_shared_ids | Strictly filtered shared mental-disorder IDs |
| `data/h5/GSE53987_series_matrix.txt.gz` and GSE251778 raw count/metadata files | complete saved expression matrices and sample metadata | Full reanalysis through `h5_analyze` functions |
| `data/pair_human_review.csv` | pair, record, design, endpoint, observation, limit | Direct pair-level human records in the fixed review |
| `data/papers48_review.csv` | returned records, screened candidates, manual class and exclusion note | Distinguish screened records from retained direct evidence |
| `data/trials48_pair_screen.csv` | product follow-up, endpoint review, evidence class | Distinguish registry or label linkage from a central neuropsychiatric trial |
| `experiment/tables/audit5_labels.csv` and `audit5_visits.csv` | study start, first retained label, visit, events, arm denominator | Audit RID formulation timing and repeated assessments |
| `data/priority_pgx/sources.csv` and saved JSONs | file, source, retrieved_kst, version, url, http, sha256 | Chemical and variant lookup plus PMID 21903774 |
| `experiment/tables/h5_nhanes_modifiers.csv` | modifier, beta, Taylor and BRR t15 intervals, taylor_fdr_bh_3_tests | PHQ-9 slope differences for sex, age and education |
| `data/ctd_human_chemical_gene_interactions.csv` and `data/human_neurotox_gene_priority.csv` | Entrez ID, gene symbol | Mapping shared Entrez IDs to symbols for GEO comparison |
| `experiment/tables/nhanes_product_modifiers.csv` | modifier, term, beta, Taylor and BRR t15 intervals, taylor_fdr_bh_3_tests | Exploratory differences in the two-marker coefficient by sex, age and education |

## Results

| Pair | Shared genes | Gene-mediated mental IDs | Strict shared mental disorders | Curated pair-context human records | Exact ClinPGx IDs |
|---|---:|---:|---:|---:|---:|
| PBO + prallethrin | 46 | 19 | 0 | 0 | 0, prallethrin queried without an exact match |
| PBO + pyrethrins | 7 | 9 | 2 | 2 | 0 |
| Permethrin + prallethrin | 35 | 17 | 2 | 0 | 1, prallethrin queried without an exact match |

The script maps all 46, 7, and 35 shared Entrez IDs to symbols and sends all three sets through the complete saved GEO matrices using the established `h5_analyze.analyze_gse53987` and `analyze_gse251778` functions. The detailed output retains every tested gene–contrast result and the contrast-wide BH correction.

| Pair | Mapped genes | Tested in at least one GEO study | Gene–contrast tests | Genes with any contrast-wide FDR < 0.05 |
|---|---:|---:|---:|---:|
| PBO + prallethrin | 46 | 45 | 428 | 0 |
| PBO + pyrethrins | 7 | 7 | 67 | 0 |
| Permethrin + prallethrin | 35 | 35 | 335 | 2 |

The two discoveries for permethrin + prallethrin are CD69 and NR4A2 in GSE251778 peripheral whole blood from participants with major depressive disorder compared with controls. Their log2 fold changes are +0.309 and +0.625, with contrast-wide BH values 0.0304 and 0.00414. This is disease-context consistency in blood. The study did not measure either pesticide ingredient, and sex and platform are confounded in the stored analysis. The result cannot be treated as a chemical exposure response or pair interaction.

## Interpretation for selection

- PBO + prallethrin remains the molecular shared-node leader. Its strict shared-disorder count is a computed zero in an existing row where both chemicals have CTD coverage. It is not a missing row. The literature screen returned 12 title/abstract records and rejected its single keyword candidate because it did not supply direct pair human neuropsychiatric evidence.
- PBO + pyrethrins has the only curated pair-context human records among the three candidates. The acute surveillance record lacks an exposed-population denominator and single-agent comparator. NCT03617926 observed no local paraesthesia in 35 RID participants at each of six assessments. The participants are not counted six times. The trial began on 2018-03-07, while the first retained RID label is dated 2021-12-06. The registry describes a pyrethrin-based shampoo, while PBO is linked through that later label. This record is product-context evidence with uncertain historical formulation, not confirmed exposure to the exact pair.
- Permethrin + prallethrin leads the reduced-source network sensitivity scenario. It also has two shared genes passing contrast-wide FDR in a blood MDD comparison. The exposure-free disease contrast does not establish a response to either chemical. Permethrin has an exact ClinPGx chemical identifier in the fixed lookup, while the prallethrin query returned no exact match. This supports coverage of permethrin in ClinPGx and does not provide a pair-specific pharmacogenomic association.

The four count types are deliberately kept separate. Their units and inferential strength differ, so summing them would create an arbitrary composite score. A zero direct central neuropsychiatric trial means none was retained after endpoint review. It does not mean zero human exposure or zero adverse events. Selection should report PBO + prallethrin as the molecular network leader and PBO + pyrethrins as the human surveillance priority. Human synergism remains unresolved for both roles.

## Provenance and limits

The analysis uses project extracts retrieved on their recorded dates. It performs no new DB query. The saved exact-name queries matched permethrin and warfarin. The other three name queries returned no matching chemical. The rs35599367 record and the tacrolimus study concern variant identity and drug pharmacokinetics. Disease bridges join chemical–gene and gene–disease records through Entrez IDs. They are hypothesis-generating paths rather than observations of a pair causing a disorder.

## Genetic variability and candidate-specific coverage

The [genetic evidence map](figures/priority_human.png) uses [four traceable links](tables/priority_pgx_edges.csv). PGX01 is the single-protein PBO inhibition record for human CYP3A4. PGX04 locates the intronic variant rs35599367 in the gene encoding that enzyme. PGX02 connects the variant to the observed tacrolimus dose comparison in 185 renal transplant recipients. T-allele carriers required a 33% lower mean daily dose than CC recipients at the same predose concentration ([Elens et al.](https://pubmed.ncbi.nlm.nih.gov/21903774/)).

PGX03 is a conditional inference. It depends on a material contribution of CYP3A4 to prallethrin clearance and incomplete compensation by other routes. The saved records contain no genotype-stratified pesticide outcome. The [exact chemical-name checks](tables/priority_pgx.csv) found IDs for permethrin and warfarin and no match for PBO, prallethrin or pyrethrins. A chemical ID establishes database coverage only. The [clinical comparison](tables/clinical_context.csv) presents these controls separately from clinical outcomes.

The [five selected contrasts](tables/candidate_decisions.csv) retain the original molecular ranks. The external comparison and genetic network guide follow-up without changing the frozen score. The two blood expression findings for the reduced-source alternative concern a diagnosis comparison in which pesticide exposure was unmeasured. They warrant a separate psychiatric question.
