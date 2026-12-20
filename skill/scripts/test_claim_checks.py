"""Regression tests for semantic units and study-context errors found in report 10."""
import unittest

import claim_checks


class ClaimChecksTests(unittest.TestCase):
    def assertBlocked(self, text, token):
        self.assertTrue(any(token.casefold() in item.casefold()
                            for item in claim_checks.errors(text)), text)

    def assertPasses(self, text):
        self.assertEqual([], claim_checks.errors(text), text)

    def test_all_findings_are_registered_for_bounded_partial_correction(self):
        examples = [
            "An Entrez Gene ID link connects 400 of 1,313 CTD disease-gene pairs [24].",
            "Dropping either source alone leaves PBO + prallethrin tied at rank 1 [26].",
            "The lead's 46-gene screen and 45-node assay-restricted set differ because the assay filter is strict [26] [28].",
            "A plausible mechanism is PBO inhibition of CYP3A4 [28].",
        ]
        found = {message for text in examples for message in claim_checks.errors(text)}
        self.assertTrue(found)
        self.assertLessEqual(found, claim_checks.MESSAGES)

    def test_ctd_join_keeps_identifier_and_row_units(self):
        self.assertBlocked(
            "An Entrez Gene ID link connects 400 of 1,313 CTD disease-gene pairs [24].",
            "distinct Entrez")
        self.assertPasses(
            "Of 1,313 distinct Entrez Gene IDs on the CTD chemical-gene side, "
            "400 matched the disease-gene extract and produced 7,880 joined rows [24].")
        self.assertBlocked(
            "The chemical-gene side contained 1,313 distinct Entrez IDs and the disease-gene "
            "side contained 400, producing 7,880 many-to-many rows [24].", "3,510")
        self.assertPasses(
            "The chemical-gene extract contained 1,313 distinct Entrez IDs, the disease-gene "
            "extract contained 3,510, 400 IDs intersected and the join produced 7,880 rows [24].")

    def test_explicit_omission_swaps_and_qualified_counts(self):
        for example in (
            "Without PubChem, PBO + prallethrin retained 65 nodes [26].",
            "Omitting EPA left 50 nodes for PBO + prallethrin [26].",
            "PBO + prallethrin had 65 nodes without PubChem [26]."):
            self.assertBlocked(example,"65, 50, 65 and 0")
        for example in (
            "The disease–gene extract contained 400 of 3,510 IDs in common [24].",
            "Only 2 of the 28 unevaluable pairs lacked mappings on both sides [26].",
            "PBO + prallethrin retained first place with 50 nodes without PubChem and 65 without EPA [26].",
            "Without PubChem, PBO + prallethrin fell from 65 to 50 nodes [26].",
            "Without EPA, PBO + prallethrin retained 65 nodes [26]."):
            self.assertPasses(example)

    def test_source_removal_does_not_invent_a_tie(self):
        self.assertBlocked(
            "Dropping either source alone leaves PBO + prallethrin tied at rank 1 [26].",
            "sole rank 1")
        self.assertPasses(
            "Dropping either source alone leaves PBO + prallethrin at sole rank 1 [26].")

    def test_source_removal_keeps_rank_not_every_node_count(self):
        self.assertBlocked(
            "That correction preserved the lead's 65 nodes under all sources and single-source "
            "exclusions [26].", "65, 50, 65 and 0")
        self.assertBlocked(
            "The lead retained 65 nodes for all sources and both single source exclusions [26].",
            "65, 50, 65 and 0")
        self.assertPasses(
            "The lead retained rank 1 under all sources and either single-source exclusion [26].")
        self.assertPasses(
            "The lead had 65, 50, 65 and 0 nodes with all sources, without PubChem, without EPA "
            "and without both; its ranks were 1, 1, 1 and tied 5 [26].")

    def test_unevaluable_pairs_keep_one_side_and_both_side_missingness(self):
        self.assertBlocked(
            "Two of the 20 evaluable pairs had a measured overlap of zero, whereas the 28 lacked "
            "mappings on both sides and were not scored as zero [26].", "26 lack a mapping")
        self.assertPasses(
            "Among 48 pairs, 20 were evaluable, including two measured zero-overlap pairs; of "
            "the 28 unevaluable pairs, 26 lacked one ingredient mapping and two lacked both [26].")

    def test_geo_bh_family_is_the_contrast_wide_gene_count(self):
        self.assertPasses(
            "In brain and blood case-control contrasts, candidate-pair coverage is not the BH "
            "family: GSE53987 uses a 20,848-gene family per contrast and GSE251778 uses 16,333 "
            "genes [32].")
        self.assertPasses(
            "The contrast-wide BH families contain 20,848 tested genes for GSE53987 "
            "and 16,333 retained genes for GSE251778 [32].")

    def test_assay_restriction_compares_like_units(self):
        self.assertBlocked(
            "The lead's 46-gene screen and 45-node assay-restricted set differ because "
            "the assay filter retains a stricter subset [26] [28].", "65 to 45")
        self.assertPasses(
            "Assay restriction reduces the lead from 46 to 31 genes and from 65 to 45 total nodes [26] [28].")

    def test_cyp3a4_direction_requires_the_directional_activity(self):
        self.assertBlocked(
            "A plausible metabolic mechanism is PBO inhibition of CYP3A4 altering prallethrin exposure [28] [29].",
            "17706609")
        self.assertPasses(
            "Activity 5066653 shows CYP3A4-directed activity of unresolved mode, so altered "
            "prallethrin exposure remains a hypothesis [28] [29].")
        self.assertPasses(
            "Activity 17706609 records PBO inhibition of CYP3A4 with IC50 3,000 nM in a "
            "single-protein assay [28].")

    def test_named_publications_keep_species_contrast_and_mechanism(self):
        bad = [
            ("The PBO fact sheet describes esterase inhibition in insects [1].", "detoxification"),
            ("In cultured rat and human hepatocytes, pyrethrins increased CYP3A4 mRNA [5].", "human hepatocytes"),
            ("A tenfold rise in 3-PBA gave a symptom count ratio of 1.50 and a separate ADHD OR of 2.42 [11].", "detected versus nondetected"),
            ("Peppermint oil inhibited CYP3A4 in vitro and in vivo using felodipine [18].", "human mechanism"),
            ("In a South India cohort of 379 patients, type II ingestion predicted admission, OR 2.55 [20].", "deliberate self-harm"),
        ]
        for text, token in bad:
            with self.subTest(text=text):
                self.assertBlocked(text, token)
        good = [
            "The PBO fact sheet describes inhibition of insect detoxification enzymes [1].",
            "In human hepatocytes, pyrethrins increased CYP3A4 mRNA; the rat results used other CYP endpoints [5].",
            "A tenfold rise in 3-PBA gave a symptom count ratio of 1.50, while ADHD OR 2.42 compared detected versus nondetected exposure [11].",
            "Peppermint oil inhibited CYP3A4 in vitro; its human felodipine result left that mechanism unresolved [18].",
            "In a South India acute deliberate-self-harm cohort of 379 patients, type II ingestion predicted admission, OR 2.55 [20].",
        ]
        for text in good:
            with self.subTest(text=text):
                self.assertPasses(text)

    def test_standalone_ctd_examples_are_named_as_standalone(self):
        self.assertBlocked(
            "The chemicals reach autism through different genes, with PBO via CYP1A1 and CYP1A2 "
            "and pyrethrins via CYP2B6 [27].", "standalone CTD")
        self.assertPasses(
            "In standalone CTD records, PBO reaches autism via CYP1A1 and CYP1A2 and "
            "pyrethrins via CYP2B6; expanded paths also contain a common CYP2B6 route [27].")

    def test_quantitative_pathway_and_assay_interpretations_cite_their_sources(self):
        self.assertBlocked(
            "The primary pair background contains 133 genes and the selected set contains 46 genes.", "[31]")
        self.assertBlocked(
            "That ChEMBL row does not resolve inhibition versus substrate activity.", "[28]")
        self.assertPasses(
            "The primary pair background contains 133 genes and the selected set contains 46 genes [31].")
        self.assertPasses(
            "That ChEMBL row does not resolve inhibition versus substrate activity [28].")

    def test_split_contrasts_and_direction(self):
        self.assertBlocked("GSE53987 used 16,333 genes for BH adjustment [32].", "BH families")
        self.assertBlocked("The 20,848 genes are not the BH family [32].", "BH families")
        self.assertBlocked("A tenfold increase in 3-PBA predicted diagnosis OR 2.42 [11].", "detected versus")
        self.assertBlocked("PBO inhibits CYP3A4 at 501.2 nM [28].", "17706609")
        self.assertPasses("The PBO assay for inhibitors and substrates targeted CYP3A4 [28].")
        self.assertPasses("The PBO assay does not establish inhibition of CYP3A4 [28].")
        self.assertPasses("GSE53987 used 20,848 genes and GSE251778 used 16,333 genes [32].")

    def test_clinical_context_caption_with_registered_studies_passes(self):
        self.assertPasses(
            "Human clinical, surveillance and population records retain their original study designs and denominators [2] [11] [16] [17] [20].")


if __name__ == "__main__":
    unittest.main()
