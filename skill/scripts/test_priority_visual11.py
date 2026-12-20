"""Regression checks for the six-panel report figure vocabulary.

These tests lock the scientific units carried inside the Matplotlib figures.
They deliberately inspect the generator text because the labels are part of
the reproducible report contract and are otherwise invisible to CSV checks.
"""
from pathlib import Path
import re
import unittest


ROOT = Path(__file__).resolve().parents[2]


class PriorityVisual11(unittest.TestCase):
    def source(self, name):
        return (ROOT / "skill" / "scripts" / "analysis" / name).read_text(encoding="utf-8")

    def test_network_shows_the_compact_curated_aop_sequence(self):
        text = self.source("priority_network.py")
        self.assertIn("1353 → 1977 → 1983", text)
        self.assertIn("2005 → 757 → 758 → 402", text)
        self.assertIn("Curated AOP sequence", text)

    def test_network_edges_expose_trace_ids_species_conditions_and_line_meaning(self):
        text = self.source("priority_network.py")
        for value in ('"E01"', '"E10"', 'r["edge_id"]',
                      "Observed or curated record", "Calculated overlap", "Inferred hypothesis",
                      "Edge scope", "Identifiers", "Species", "Conditions",
                      "Activity 5066653, potency 501.2 nM", "Activity 17706609, inhibition IC50 3,000 nM",
                      "AID 2283374, PBO alone", "AID 2283374, prallethrin alone", "PMID 16762269"):
            self.assertIn(value, text)
        self.assertIn('"analyst-inferred": "inferred hypothesis"', text)

    def test_assay_panel_names_the_units_and_separate_exposure_designs(self):
        text = self.source("priority_panels.py")
        self.assertIn("Teaching example only", text)
        self.assertIn("Type undetermined", text)
        self.assertIn("Panel A shows counts, not effect sizes.", text)
        self.assertIn("Separate single-agent assay calls. No mixture treatment.", text)
        for value in ("Bliss expected {e:.0%}", "Joint {joint:.0%}", "Δ {offset}",
                      "screen.eligible_triplets.sum()",
                      "pairs with comparable A, B and joint effects"):
            self.assertIn(value, text)

    def test_interaction_panel_uses_named_studies_and_explicit_overlap_scope(self):
        text = self.source("priority_panels.py")
        start = text.index("def interactions():")
        end = text.index("def sensitivity():")
        panel = text[start:end]
        for value in ("Claus Henn et al. (2012)", "Prenatal PBO\\nHorton 2011",
                      "OP + pyrethroid biomarkers\\nEadeh 2023",
                      "Imidacloprid + acetamiprid\\nCheng 2020",
                      "Ingredient-name overlap only (not a shared response)",
                      "No project pair has both ingredients in one comparison"):
            self.assertIn(value, panel)
        self.assertIsNone(re.search(r'\[[0-9]+\]', panel),
                          "Figure 7 must not bake reference-order numbers into the artwork")

    def test_geo_panel_distinguishes_candidate_coverage_from_bh_family(self):
        text = self.source("priority_panels.py")
        self.assertIn("Tested = candidate-pair genes available in that contrast", text)
        self.assertIn("20,848 brain; 16,333 blood", text)
        self.assertIn('"p<.05","BH":"q<.05","Tested":"tested"', text)
        self.assertIn('(-6.8,"Raw"),(0,"BH"),(6.8,"Tested")', text)
        for value in ("CD69","NR4A2","REV3L","set_fdr_bh","contrast-wide · 16,333 genes"):
            self.assertIn(value, text)

    def test_human_panel_displays_traceable_candidate_pgx_context(self):
        text = self.source("human_priority.py")
        self.assertIn("Named-pair context records", text.replace("\\n", " "))
        self.assertIn("Diagnosis datasets; no pesticide exposure measurement", text)
        for value in ("CYP3A4 variability around PBO + prallethrin",
                      "CYP3A4*22", "rs35599367", "Tacrolimus dose requirement",
                      "Pesticide genotype", "Candidate-specific ClinPGx",
                      "recorded evidence", "conditional inference",
                      "Elens 2011 · PMID 21903774", "Conditional human hypothesis",
                      "priority_pgx_edges.csv"):
            self.assertIn(value, text)

    def test_human_panel_reserves_separate_axis_and_note_bands(self):
        text = self.source("human_priority.py")
        self.assertIn("fig.add_axes([.28,y,.52,.135])", text)
        self.assertIn("plot_differences(modifiers,.490,", text)
        self.assertIn("plot_differences(product,.290,", text)
        self.assertIn("fig.text(.96,.638,", text)
        self.assertIn("BH across three Taylor tests per panel", text)
        self.assertIn("nhanes_product_modifiers.csv", text)


if __name__ == "__main__":
    unittest.main()
