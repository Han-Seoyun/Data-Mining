# Scientific claim contract

Apply this contract to the overview, prose, captions, tables and conclusion. It is a claim-level contract, not a required outline. A claim that is absent does not need a warning. A claim that is present must satisfy the matching rule and cite the listed source in the same sentence or caption.

## Decision and argument

- Select piperonyl butoxide (PBO) + prallethrin for molecular follow-up. It has 46 shared Entrez genes and 19 psychiatric MeSH IDs reached through those shared genes, 65 nodes and rank 1/20 [26]. These nodes measure evidence overlap, not exposure or risk.
- Include `priority_ranks` exactly once. Explain all four conditions for the same 12 evaluable pairs. The lead has 65, 50, 65 and 0 nodes with all sources, without PubChem, without EPA and without both. Its ranks are 1, 1, 1 and tied 5 [26]. With both databases removed, permethrin + prallethrin leads with 6 nodes, while PBO + pyrethrins has 1 node and rank 4/12 [26]. Dropping the highest-impact lead gene leaves 60 nodes and rank 1 [27].
- Keep PBO + pyrethrins as a separate symptom-surveillance priority. It has 8/111 product co-listings, crude p=0.0001984 and BH q=0.125 across 630 possible pairs [23]. The molecular lead has 3/111 co-listings. The CDC 34/94 reports with neurological signs use a different source and denominator [2].
- In Conclusion synthesize the lead, the reduced-source counterexample, the surveillance priority and the open human joint-effect question once. Under a separate heading Experimental Challenges and Improvements immediately afterward, explain the attempt, problem, correction and verified result using the fixed-cohort analysis [26] or the assay correction [28].

## Chemical, identifier and network boundaries

- Keep prallethrin, permethrin and pyrethrins distinct in every paragraph. Do not use evidence for pyrethrins as evidence for prallethrin.
- Include `priority_network` exactly once. Use solid navy for database-recorded links, solid teal for computed intersections and dashed orange for analyst inference [26] [27] [28] [29]. The prallethrin-to-AOP-class bridge is inferred. Curated AOP event-to-event links are recorded. For each network edge, preserve the endpoint and evidence identifiers, species or applicability, and assay or computation conditions from the edge register. AOP applicability is distinct from the species of a measured exposure.
- PubChem numbers are AIDs. EPA invitroDB numbers are AEIDs. Write `AEID 2131`, not `AID 2131`. ChEMBL 5066653 is an activity ID.
- ChEMBL activity 5066653 reports active PBO–CYP3A4 potency of 501.2 nM in an assay for inhibitors and substrates [28]. Activity 5066653 leaves the mode unresolved [28]. Activity 17706609 measured inhibition of human CYP3A4 by PBO in a single protein format (IC50 3,000 nM) [28]. Altered prallethrin internal exposure remains a metabolic hypothesis [28].
- PubChem AID 2283374 contains separate single-chemical records for the two lead ingredients and maps to SLC6A3. It is not a mixture experiment. A gene–disease link from SLC6A3 to schizophrenia is a separate CTD-derived literature association.
- STRING is a downstream protein-network analysis [30]. The shared-node screen uses CTD, ChEMBL, EPA and PubChem plus the documented paper rows in the frozen edge table. Do not list STRING as an input source for the 46 shared genes.
- In priority_assays only, for PBO + prallethrin at KE 1983, distinguish 19 shared rat-cell assay IDs, two cytotoxicity readouts and 17 neural readouts. Among the 17, two are active for both chemicals, ten inactive for both and five discordant [29]. The activity calls have no signed direction. AOP 442 is class-level evidence and is not a measured lead-mixture response.

## Statistical units and denominators

- For pathway enrichment, the pair background contains 133 genes and the selected lead set contains 46 genes. KEGG hsa00980 contains 9 pathway genes, 8 overlapping the selected set; 218 pathways were tested and BH q=0.0636. Reactome R-HSA-211981 contains 11 pathway genes, 10 overlapping the selected set; 612 pathways were tested and BH q=0.0597 [31]. Do not write “8 of 133” or use the number of tested pathways as a gene denominator.
- The strict-set KEGG q=0.00330 and project-background q=3.32e-6 are sensitivity results. The pair-background full-set results above are primary. Present a primary q above 0.05 before interpreting significant sensitivity results.
- STRING maps 44/46 symbols. At combined score ≥0.7 there are 120 functional edges, 115 with any non-text evidence, 68 with experimental support, 18 with experimental score ≥0.7, and 26 edges in the separate physical query [30]. These are evidence-channel filters, not five independent networks.
- GEO set coverage and the BH family are different denominators. The lead has 45/46 genes tested in at least one of 10 contrasts and zero contrast-wide discoveries. GSE53987 tests 20,848 genes per contrast and GSE251778 tests 16,333 genes. The legacy 12-gene REV3L q=0.00367 is exploratory; its whole-transcriptome hippocampal q=0.341 is primary [32].
- The alternative permethrin + prallethrin pair has two contrast-wide discoveries, CD69 and NR4A2, in GSE251778. Sex and platform are confounded and participant pesticide exposure was not measured [32].
- In audit5_bridge, PBO + pyrethrins has only one-sided KE 1983 coverage. Count 19 PBO records (4 active) and zero records for pyrethrins [29]. Label missing data explicitly. Keep matched AIDs and any prallethrin extrapolation in the lead section.
- NHANES Product uses N=1,640; Detected uses N=1,448. The centered log2 product coefficient is 0.0273, Taylor CI −0.077 to 0.132 and BRR CI −0.079 to 0.134 [33]. Panel B minimum q=0.286 concerns differences in the 3-PBA slope. Panel C minimum q=0.378 concerns differences in the two-marker product coefficient. Each family adjusts three Taylor tests separately. Both sets of Taylor and BRR modifier intervals cross zero [33]. Biomarkers do not identify either named pair.

## Human evidence and citations

- Include `priority_human` exactly once. Use it to separate disease projections, whole-transcriptome results, survey estimates, pair-context records and pharmacogenetic context [27] [32] [33] [34]. Counts of case or trial records are review yields, not event rates or comparative risks.
- In Wagner-Schuman et al., a tenfold increase applies to urinary 3-PBA concentration. The hyperactivity–impulsivity symptom count ratio is 1.50; the separate ADHD diagnosis OR of 2.42 compares detected versus undetected 3-PBA [11]. Never describe symptoms as the quantity increased tenfold.
- The cross-sectional bed-net study counted 3 headache entries among 503 adverse-event entries for deltamethrin and 0 among 140 for deltamethrin plus PBO [16]. Both denominators cover all recorded event types. Do not label them as headaches or participants. The South India hospital cohort uses [20].
- CYP3A4*22 rs35599367 is a tacrolimus pharmacokinetic example [42], not evidence for pesticide-mixture susceptibility. ClinPGx exact-name searches missed PBO, prallethrin and pyrethrins [34].
- Match named sources to the fixed registry. Wolansky dose-additivity is [4]. Horton prenatal PBO/permethrin is [13]. Dresser peppermint-oil CYP3A4 is [18]. EFSA sorbitan assessment is [19]. Never substitute GEO [6], GEO [7] or Santos [8] for these sources.
- Put the evidence number in the same sentence or caption as every quantitative claim. Use [26] for rankings, [27] for disease and hub sensitivity, [28] for assay provenance, [29] for AOP evidence, [30] for STRING, [31] for pathways, [32] for GEO and [33] for NHANES. Adjacent citations do not ground an unrelated sentence.

## Displays, prose and correction behavior

- Every selected display key must exist in `experiment/display_sources.csv`. Never request a raw literature table or an unregistered display. English reports may contain English display text only.
- Use `priority_ranks`, `priority_network` and `priority_human` once each. Include TABLE `db_questions` and TABLE `analysis_corrections` once each to show the database questions and the attempts, errors and improvements required by the course. Avoid a second display of the same comparison unless it adds a distinct unit or inference.
- Write compact paragraphs organized around one scientific question. Give the observation, denominator, interpretation and precise boundary. Preserve measured null or imprecise results. Do not repeat generic sentences such as “does not prove,” “does not establish,” “does not mean,” or “is only.”
- Replace vague terms such as “signal,” “bridge,” “coverage,” “human relevance,” and “evidence strength” with the record count, identifier relation, species, assay endpoint, population or statistical estimate that the term means.
- A deterministic science mismatch requires correction of the affected claim and its local interpretation. Editorial warnings, stylistic repetition and an optional omitted topic do not invalidate an otherwise complete manuscript. Preserve all valid blocks during partial correction. When the caller requests a patch, return only the requested fields or blocks. A full-manuscript request still returns the complete manuscript.

## Response comparison and source placement

- Treat the effect axis as increasing adverse response. Under Bliss independence [43], compare a joint fraction with A + B − A×B only when the system, endpoint, time, baseline and constituent exposure levels match. Separate response additivity from the dose-addition comparator in [4]. The projected teaching values and the 48-pair review have distinct inputs [44]. Keep the example in the graphic, with no numerical candidate classification.
- Tie the conditional clearance and internal prallethrin exposure hypothesis [28] to the class-level neural inference [29] in Conclusion. The screening rank [26] and surveillance rationale [23] [2] address separate questions. Cite the absent joint comparison [44] at the point of interpretation. The bronchial study [45] uses a different partner. Exclude it as direct evidence for the selected pair.
- The database overview [24] is an inventory. Pair the AOP event count with [29], AID filtering with [28], the fixed cohort with [26], the NR3C1 contrast with [27] and exact STRING identities with [30]. Use these sources in each sentence carrying the corresponding claims, including captions.

### Comparing published outcomes with the project
- In priority_interactions use the four cohort studies and three cell studies as seven separate publications [50]. A repeated endpoint, a second sampling age and an overlapping database record never add another study. Separate model-specific direction from the underlying observation.
- At 12 months the lead–manganese interaction intervals excluded zero for both Bayley outcomes. At 24 months both spanned zero in the main models [51]. Age is the blood collection time. An across-model significance comparison cannot establish a change over time. Use the adjusted interaction estimates, not total slopes or risk differences.
- Keep the prenatal PBO association [13], the class-biomarker ADHD analysis [46], and author interpretations for metals [47] within their settings. The human-derived cells test oxidative endpoints for six pyrethroids [48], growth inhibition [49] and cytotoxicity [52]. Antagonism is relative to the selected reference, with no inference of clinical benefit.
- Compare the exact substances within one contrast. Never assign a subtype from two separate studies, the fish evidence [53], a reagent mention [54], or the secondary claim [55]. The study selection is purposive. Keep the arithmetic example in the Bliss plot and the conditional mechanism in the preceding network. Leave missing values empty.
