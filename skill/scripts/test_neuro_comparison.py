"""Offline literature, identity, interpretation and prompt checks."""
from collections import Counter
import json
import unittest

from analysis import neuro_comparison as nc
import compose
import interaction_rules
import manuscript
import partial
import release_review


class NeuroComparison(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.studies, cls.archive, cls.hits, cls.decisions = nc.verify_review()
        cls.pairs = nc.compare(cls.studies, cls.archive, cls.hits, cls.decisions)

    def test_two_denominators_and_duplicate_publications(self):
        self.assertEqual((len(self.archive),len({p for _,p in self.archive if p}),
                          sum(not p for _,p in self.archive)),(689,458,155))
        self.assertEqual((len(self.hits),len(self.decisions)),(9,12))
        self.assertEqual(self.decisions["35296421"]["source_pair_indices"],"4|7")
        self.assertEqual(self.decisions["2547381"]["evidence_role"],"method reagent")
        self.assertEqual(self.decisions["23460558"]["system"],"Oreochromis niloticus brain")
        self.assertEqual(Counter({r["pmid"]:r["population"] for r in self.studies}.values()),
                         {"human cohort":4,"human-derived cells":3})

    def test_names_are_scoped_and_not_effects(self):
        self.assertEqual(Counter(x["overlap"] for x in self.pairs),
                         {"neither ingredient":27,"one ingredient":19,"split across studies":2})
        self.assertEqual([x["pair_index"] for x in self.pairs if x["overlap"]=="split across studies"],["8","10"])
        self.assertTrue(all(not x["same_contrast_pmids"] and not x["binary_experiment_pmids"]
                            and x["bliss_status"]=="not estimable" for x in self.pairs))
        self.assertEqual(sum(bool(x["rank"]) for x in self.pairs),20)
        self.assertEqual(self.pairs[6]["rank"],"1/20")
        self.assertEqual(self.pairs[6]["shared_names"],"Piperonyl butoxide")
        self.assertEqual(self.pairs[8]["shared_names"],"")
        self.assertEqual(nc.match(("Deltamethrin","Cyphenothrin"),self.studies)["same_contrast_pmids"],"25688004")
        self.assertFalse(nc.match(("Deltamethrin","Cyphenothrin"),self.studies)["binary_experiment_pmids"])
        record = dict(pmid="123", inventory_names="B|A", substances="a|b",design="binary mixture")
        self.assertEqual(nc.match(("A","B"),[record])["binary_experiment_pmids"],"123")

    def test_denominators_and_uncertainty(self):
        info=json.loads((nc.SNAP/"bayley_table2.json").read_bytes())
        self.assertEqual(info["pmid"],"21885384")
        cells=info["adjusted_high_Mn_by_lead"]
        self.assertEqual([(x["endpoint"], x["month"],x["n"],x["ci_high"]<0) for x in cells],
                         [("MDI",12,275,True),("MDI",24,437,False),("PDI",12,275,True),("PDI",24,437,False)])
        self.assertTrue(all(x["ci_low"]<0 for x in cells))

    def test_caption_guide_and_correction_are_consistent(self):
        key="priority_interactions"
        self.assertNotIn(key,partial.REQUIRED)
        self.assertEqual(manuscript.display_source_path(key),"experiment/tables/priority_interactions.csv")
        for mode in ("complete","patch","plan"):
            msg=compose.packet(mode)
            for term in ("FIG priority_interactions [13] [46] [47] [48] [49] [50] [51] [52]",
                         "experiment/tables/priority_interactions.csv","data/neuro_comparison/bayley_table2.json",
                         "two spurious matches",'"split across studies":2','"n":275','"n":437'):
                self.assertIn(term,msg)

    def test_avoid_transferring_effects_and_overblocking(self):
        for line in ("A regression interaction was reported for childhood cognition [47].",
                     "The OP and pyrethroid biomarkers showed no interaction for ADHD symptoms [46].",
                     "Six pyrethroids were consistent with dose addition [48].",
                     "SK-N-SH cells showed synergy and antagonism under different conditions [49].",
                     "A cohort interaction coefficient was −1.27 [51].",
                     "The fish study did not establish synergy for PBO and prallethrin [53]."):
            self.assertFalse(release_review.contradictions(line))
            self.assertFalse(list(interaction_rules.literature_advice(line)))
        for line in ("Pooling the studies confirms synergy for PBO and prallethrin [50].",
                     "Pair 10 showed synergy in humans [53].","PBO + prallethrin was additive [55]."):
            self.assertTrue(release_review.contradictions(line))
        self.assertTrue(list(interaction_rules.literature_advice("Cheng reported a cell result [48].")))
        self.assertTrue(list(interaction_rules.literature_advice("No interaction confirms additivity [46].")))
        self.assertFalse(release_review.contradictions("Cheng reported a cell result [48]."))
