# Net5: STRING channel sensitivity and pair-specific pathway enrichment

## Decision result

The frozen analysis does not add a robust shared pathway for piperonyl butoxide (PBO) plus pyrethrins. The seven expanded shared genes produce no KEGG or Reactome term with Benjamini-Hochberg false-discovery rate (BH FDR) below 0.05 under the 123-gene pair-mapped background. The conclusion is unchanged after removing PubChem, EPA, or both, and after replacing the pair-conditional background with all 1,321 genes mapped anywhere in the project.

STRING v12.5 similarly becomes sparse when evidence channels are restricted. The seven focal shared genes have four full-network edges at combined score at least 0.700, three edges with a nonzero experimental channel, one edge with experimental-channel score at least 0.700, and no physical-network edge at score at least 0.700. The one high experimental-channel edge is NR1I2–CYP3A4 (`escore=0.714`). These results support a target-context screen, not a measured chemical mixture interaction.

## Fixed inputs and query scope

The online collection was performed at `2026-12-16T13:37:58+00:00`; exact URLs, query parameters, byte counts, and SHA-256 hashes are in `../data/net5/net5_source_manifest.csv`.

- STRING version 12.5, Homo sapiens taxon 9606, required combined score 700, zero added nodes. Functional and physical networks were saved separately for the focal shared genes, psychiatric bridge genes, and their union.
- KEGG 2021 Human and Reactome 2022 gene-set libraries were frozen as GMT files from Enrichr. A separate KEGG REST human pathway list preserves stable `hsa` identifiers where the Enrichr term name maps unambiguously.
- The main ORA universe contains the 123 unique human genes actually mapped to PBO or pyrethrins in the fixed project extract. It is conditional on the project's CTD, ChEMBL, EPA, and PubChem coverage and is not a whole-genome background.
- A second sensitivity universe contains all 1,321 unique genes mapped to any project chemical. Source-exclusion universes contain 111 genes without PubChem, 123 without EPA, and 68 without PubChem or EPA.

The main hit lists contain 68 PBO genes, 62 pyrethrins genes, and their seven-gene intersection: `CD40, CYP2B6, CYP3A4, ESR1, NR1I2, NR3C1, REV3L`. The intersection falls to six without PubChem, four without EPA, and one (`CYP3A4`) without both.

## Methods

### STRING channel sensitivity

NetworkX constructs an undirected graph with every queried gene retained, including isolates. Five filters are compared:

1. full functional network, combined score at least 0.700;
2. at least one non-text channel above zero;
3. experimental channel above zero;
4. experimental channel at least 0.700;
5. physical STRING network, combined score at least 0.700.

The output records edge count, connected nodes, isolates, components, density, mean degree, transitivity, every STRING channel score, and the functional/physical membership of each edge. A STRING association is treated as functional context rather than proof of direct binding.

### KEGG and Reactome over-representation analysis

The data supply discrete gene lists rather than a full ranked assay-wide statistic, so over-representation analysis (ORA) is appropriate and preranked GSEA is not. GSEApy was therefore not added as a dependency. Every pathway with at least one background-mapped gene is tested using a one-sided Fisher exact test. BH correction is applied separately within each library and hit-set/background scenario, including pathways with zero hit overlap as p=1 tests.

Analyses cover:

- PBO genes, pyrethrins genes, and the seven shared genes under the 123-gene pair universe;
- shared genes after PubChem, EPA, and joint PubChem/EPA exclusion, each with its corresponding filtered universe;
- the seven shared genes under the 1,321-gene all-project universe.

`tables/net5_pathway_overlap.csv` also compares the ingredient-specific gene overlap inside every pathway. For a pathway, Jaccard is `|PBO genes ∩ pyrethrins genes| / |PBO genes ∪ pyrethrins genes|`; it is descriptive and is not a synergy score.

## Results

### STRING

| Query set | Full | Non-text | Experiment >0 | Experiment ≥0.700 | Physical |
|---|---:|---:|---:|---:|---:|
| Seven focal shared genes | 4 | 4 | 3 | 1 | 0 |
| Six psychiatric bridge genes | 5 | 4 | 0 | 0 | 1 |
| Twelve-gene union | 17 | 16 | 8 | 2 | 2 |

The psychiatric bridge subnetwork has no edge with a nonzero experimental channel, although one association remains in the physical network. Consequently, combined STRING scores alone would overstate assay-supported connectivity for that layer.

### Pathway enrichment and background sensitivity

The focal shared set has zero BH-significant pathways in all five backgrounds/source scenarios.

| Shared-gene scenario | Background genes | Shared genes | Best nominal term | Nominal p | BH FDR |
|---|---:|---:|---|---:|---:|
| Full pair mapping | 123 | 7 | Reactome Regulation of RUNX2 Expression and Activity, R-HSA-8939902 | 0.00817 | 1.000 |
| Exclude PubChem | 111 | 6 | Reactome SUMOylation of Intracellular Receptors, R-HSA-4090294 | 0.0334 | 1.000 |
| Exclude EPA | 123 | 4 | KEGG Drug metabolism; Enrichr label is ambiguous, so no `hsa` ID was assigned | 0.0266 | 1.000 |
| Exclude PubChem and EPA | 68 | 1 | KEGG Bile secretion, hsa04976 | 0.0147 | 1.000 |
| All project-mapped genes | 1,321 | 7 | Reactome SUMOylation of Intracellular Receptors, R-HSA-4090294 | 0.000072 | 0.107 |

Ingredient-specific analyses are stronger but different: PBO has four BH-significant Reactome terms led by Metabolism (`R-HSA-1430728`, 28 overlaps, BH FDR 0.00145), while pyrethrins has six significant terms led by KEGG Apoptosis (`hsa04210`, 33 overlaps, BH FDR 0.000029). This divergence reflects both biology and source composition: PBO records are dominated by xenobiotic-metabolism assays, whereas many pyrethrins CTD records map to apoptosis. It does not demonstrate a common mixture pathway.

Across the 123-gene universe, 34 of 206 KEGG pathways and 73 of 607 Reactome pathways contain at least one gene from each ingredient. Median Jaccard is zero for both libraries. The largest shared-gene count in either library is three. The highest multi-gene Jaccard is 0.667 for Reactome Regulation of RUNX2 Expression and Activity (`ESR1, NR3C1` shared; three union genes). Exact ingredient overlaps and stable IDs are in `tables/net5_pathway_overlap.csv`; source-level summaries are in `tables/net5_pathway_source_summary.csv`.

## Figure

`figures/net5_channel_pathway_sensitivity.png` is a deterministic 300-DPI Matplotlib figure with an English suptitle. Panel A shows the fixed union STRING network; panel B shows channel-filter retention including both experimental thresholds; panel C shows only five nominally ranked shared-gene pathways and states that none survives BH correction. Full pathway names, pathway IDs, p-values, BH FDR values, and overlap genes remain in the CSV rather than being compressed into the figure.

## Reproduction

Run from `기말고사/`.

```text
# Optional online refresh; writes a new frozen snapshot in data/net5/
python -B -X utf8 skill/scripts/analysis/net5_collect.py

# Required offline replay from frozen data only
python -B -X utf8 skill/scripts/analysis/net5_analyze.py --check

# Two independent temporary replays; all CSV and PNG outputs must be byte-identical
python -B -X utf8 skill/scripts/analysis/net5_test.py
```

Offline dependencies verified in this run: pandas 3.0.5, NumPy 2.4.1, SciPy 1.18.1, NetworkX 3.7, and Matplotlib 3.10.8. Online collection additionally uses Requests 2.34.2.

## Output map

- Frozen inputs: `../data/net5/net5_gene_sets.csv`, six STRING TSV files, two GMT files, KEGG pathway list, source manifest.
- Computed tables: `tables/net5_gene_set_summary.csv`, `tables/net5_string_edges.csv`, `tables/net5_string_sensitivity.csv`, `tables/net5_pathway_ora.csv`, `tables/net5_pathway_overlap.csv`, `tables/net5_pathway_source_summary.csv`.
- Figure: `figures/net5_channel_pathway_sensitivity.png`.
- Code: `../skill/scripts/analysis/net5_collect.py`, `../skill/scripts/analysis/net5_analyze.py`, `../skill/scripts/analysis/net5_test.py`.

## Procedural tooling reference

Kassis T, Agarwal V, He Y, Patel D, Brueckner AM. *Scientific Agent Skills: A Library of Procedural Knowledge for Research Agents*. arXiv:2609.00065v2 (2026). https://doi.org/10.48550/arXiv.2609.00065
