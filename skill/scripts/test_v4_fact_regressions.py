"""Regression fixtures for three explicit scientific errors found in report v4."""
import unittest

import complete_run
import partial
import release_review
from test_complete_run import sample


TCPY = ("3-PBA and TCPy represent different pesticide classes [14]. "
        "TCPy is an organophosphate-related marker.")
SEVERITY = (
    "Walters reports 31 of 407 cases in the combined moderate, high-severity, "
    "or fatal category [10]."
)
SOURCE_SENSITIVITY = (
    "PBO + prallethrin stays first when either PubChem or EPA alone is removed. "
    "Only joint removal changes the leader [26]."
)


class V4FactRegressionTests(unittest.TestCase):
    def test_v4_false_assertions_route_to_the_affected_paragraph_only(self):
        wrong = {
            "Urinary 3-PBA and 3,5,6-trichloro-2-pyridinol (TCPy) are "
            "metabolites of different pyrethroid classes [14].": TCPY,
            "The Pacific Northwest review yielded 31 of 407 severe cases [10].": SEVERITY,
            "Removing either source alone preserves the lead, so the primary choice "
            "depends on retaining both source types [26].": SOURCE_SENSITIVITY,
        }
        for sentence, correction in wrong.items():
            with self.subTest(sentence=sentence):
                self.assertEqual(release_review.contradictions(sentence), [correction])
                plan, sections = complete_run.decode(sample())
                sections[0].insert(0, ["P", sentence])
                self.assertEqual(set(partial.targets(plan, sections)), {"s0.b0"})

    def test_overview_cannot_reverse_the_sensitivity_result(self):
        plan, sections = complete_run.decode(sample())
        plan["overview"] = ["The molecular ranking depends on retaining PubChem and EPA "
                            "together, whereas retaining either source preserves the lead [26]."]
        self.assertIn("o0", partial.targets(plan, sections))

    def test_correct_assertions_do_not_trigger_correction(self):
        correct = (
            "3-PBA and TCPy are biomarkers of different pesticide classes [14].",
            "TCPy is not a pyrethroid metabolite. It is a chlorpyrifos biomarker [14].",
            "TCPy is a metabolite of chlorpyrifos, not a pyrethroid biomarker [14].",
            "31 of 407 included moderate and severe cases [10].",
            "The primary choice does not depend on retaining both source types [26].",
            "The review classified 31 of 407 cases as moderate, high-severity, or "
            "fatal illness [10].",
            "Removing either PubChem or EPA alone preserves the lead; only joint "
            "removal changes the leader [26].",
            "Both EPA and PubChem were retained in the full analysis [26].",
            "Both EPA and PubChem must be removed to change the leader [26].",
        )
        for sentence in correct:
            with self.subTest(sentence=sentence):
                self.assertEqual(release_review.contradictions(sentence), [])

    def test_correction_messages_keep_stable_source_ids(self):
        from compose import source_registry
        self.assertEqual(source_registry()[14]["id"], "UPHOPM_H")
        self.assertIn("[14]", TCPY)
        self.assertTrue(SEVERITY.endswith("[10]."))
        self.assertTrue(SOURCE_SENSITIVITY.endswith("[26]."))


if __name__ == "__main__":
    unittest.main()
