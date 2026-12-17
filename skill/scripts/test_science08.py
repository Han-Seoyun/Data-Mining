"""Regression fixtures for scientific errors found in the 07 reports."""
import unittest

import evidence_gate
import science08


class Science08Tests(unittest.TestCase):
    def test_explicit_citation_identity_mismatches_block(self):
        bad = {
            "Horton et al. reported prenatal PBO results [4].": "Horton",
            "Wolansky et al. reported dose additivity [6].": "Wolansky",
            "Dresser et al. studied peppermint oil [7].": "Dresser",
            "EFSA evaluated sorbitan esters [8].": "EFSA",
            "PMID 21300677 reported prenatal PBO exposure [4].": "21300677",
        }
        for text, token in bad.items():
            with self.subTest(text=text):
                self.assertTrue(any(token.casefold() in e.casefold() for e in science08.block_errors(text)))
        self.assertFalse(science08.block_errors("Horton et al. reported prenatal PBO results [13]."))

    def test_scientific_misinterpretations_block(self):
        bad = [
            "ChEMBL activity 5066653 reports PBO inhibition of CYP3A4 at 501.2 nM [28].",
            "The assay was AID 2131 [28].",
            "Permethrin was active in AID 2283374 [28].",
            "The entire AOP-Wiki chain is shown with dashed links [29].",
            "STRING was a common-node screen source for the 46 shared genes [30].",
            "The 7/7 set was the GEO BH correction universe [32].",
            "KEGG contained 8 of 133 genes [31].",
            "The inventory produced adverse-event rates [23].",
            "The CDC report does not identify the pair [2].",
            "PBO + prallethrin is supported by pyrethrins CYP3A4 mRNA data [5].",
            "The 1.50 ratio was per tenfold increase in hyperactivity symptoms [11].",
            "The result was significant at p=0.0001984 and q=0.125 [23].",
        ]
        for text in bad:
            with self.subTest(text=text):
                self.assertTrue(evidence_gate.block_errors(text))

    def test_correct_scientific_boundaries_pass(self):
        good = [
            "ChEMBL activity 5066653 reports active Potency of 501.2 nM; the row does not establish inhibitor direction [28].",
            "EPA AEID 2131 was retained [28].",
            "The inferred prallethrin-to-AOP link is dashed, while the curated event-to-outcome link is solid [29].",
            "Of 46 selected genes from a 133-gene background, eight overlapped a nine-gene KEGG pathway; 218 pathways were tested (q=0.0636) [31].",
            "A tenfold increase in urinary 3-PBA concentration corresponded to a 1.50 symptom count ratio [11].",
            "The inventory signal had p=0.0001984 and BH q=0.125, above 0.05 [23].",
        ]
        for text in good:
            with self.subTest(text=text):
                self.assertFalse(evidence_gate.block_errors(text))

    def test_advice_is_not_a_blocker(self):
        text = "This does not prove synergy. It does not establish causation. It cannot determine risk."
        self.assertTrue(science08.advice(text))
        self.assertFalse(science08.block_errors(text))

    def test_pair_evidence_placement_uses_section_context(self):
        text = "ChEMBL activity 5066653 reports PBO potency, while pyrethrins CTD records increased CYP3A4 mRNA [5] [28]."
        self.assertTrue(science08.context_errors("Molecular Common-Node Screen and Lead Assay", [text]))
        self.assertFalse(science08.context_errors("Symptom Surveillance Pair", [text]))


if __name__ == "__main__":
    unittest.main()
