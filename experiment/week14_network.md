# Week 14 focal-pair connection map

`week14_network.py` rebuilds the final-pair map from the fixed ChEMBL, CTD and Reactome extracts. The associated edge table records the identifier, species, condition, relation, source file and interpretation for every line.

- Solid arrows encode a relation recorded in a source database. Their direction is the database path direction and does not automatically establish biological causality.
- The dashed line without an arrow is the analyst-inferred PBO–pyrethrins connection. It is based on a common CYP3A4 and Phase I metabolism context assembled from different records. No matched human mixture endpoint is present.
- The CTD autism paths use different genes for the two chemicals and all refer to PMID 35663546. The three paths therefore do not count as three independent studies.
- Species scope is edge-specific. The chemical-gene half of each CTD psychiatric path comes from the fixed human chemical-gene extract, so it is labelled *Homo sapiens*. The fixed gene-disease bridge does not preserve a species field, so those edges remain explicitly labelled *species not separated* rather than being promoted to human evidence.
- This network ranks interaction potential through common nodes. It cannot classify the pair as synergistic, additive or antagonistic without compatible single-agent and mixture effects.

Rebuild into a clean directory with Python 3.12 and Matplotlib. Compare the regenerated CSV and PNG by SHA-256 or pixel equality.

```text
python -B -X utf8 skill/scripts/analysis/week14_network.py --out <output-directory>
```
