"""Regression checks for result-specific citations in table captions and prose."""
import unittest

import claim_checks
import science08


class CitationContextAdvice(unittest.TestCase):
    def advice(self, text):
        return claim_checks.citation_context_advice(text)

    def test_aop_event_count_needs_primary_aop_source(self):
        bad = "The extract includes 7 events in AOP 442 [24]."
        self.assertTrue(any("[29]" in item for item in self.advice(bad)))
        self.assertFalse(self.advice("The extract includes 7 events in AOP 442 [24] [29]."))

    def test_correction_caption_needs_each_result_source(self):
        caption = ("The table records the same 12 pairs [24], 57 to 48 AIDs [28], "
                   "44 human proteins [24] and NR3C1 omission from 9 to 3 [24].")
        findings = self.advice(caption)
        self.assertEqual(len(findings), 3)
        self.assertTrue(any("[26]" in item for item in findings))
        self.assertTrue(any("[30]" in item for item in findings))
        self.assertTrue(any("[27]" in item for item in findings))

        fixed = ("The table records the same 12 pairs [26], 57 to 48 AIDs [28], "
                 "44 human proteins [30] and NR3C1 omission from 9 to 3 [27].")
        self.assertFalse(self.advice(fixed))

    def test_adjacent_citation_does_not_cover_previous_sentence(self):
        text = "STRING resolved 44 human proteins. NR3C1 omission reduced terms from 9 to 3 [27] [30]."
        findings = self.advice(text)
        self.assertEqual(findings, [claim_checks.CITATION_CONTEXT["string mapping"][1]])

    def test_correct_unrelated_counts_do_not_trigger(self):
        for text in (
            "The study included 44 human participants [20].",
            "Seven events were recorded during six visits [17].",
            "AOP 442 is a class-level hypothesis [29].",
            "The 48 AIDs are single-agent records [28].",
        ):
            with self.subTest(text=text):
                self.assertFalse(self.advice(text))

    def test_missing_source_is_advice_not_blocking_error(self):
        text = "The correction table reports 44 human proteins and NR3C1 omission from 9 to 3 [24]."
        self.assertTrue(science08.advice(text))
        self.assertFalse(science08.block_errors(text))


if __name__ == "__main__":
    unittest.main()
