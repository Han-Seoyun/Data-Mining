"""No report or provider invocation. Exercise the same packet builder and validators as write."""
import unittest,json
from compose import charts,source_registry,validate_citations,packet,parse,ROOT
from editorial_audit import flags
class Cycle5(unittest.TestCase):
    def test_author_inputs(self):
        prompt=packet('plan')
        for key in ('audit5_mental','h5_geo_contrasts.csv','priority_geo','priority_sensitivity','0.341','NR3C1','1,321','1.50 per TENFOLD','Cha2014'):
            self.assertIn(key,prompt)
        # Preserve the surveillance analyses and avoid a second version of each comparison.
        menu=json.loads(prompt.split('Available FIG keys: ',1)[1].splitlines()[0])
        for archived,current in [('net5_channel_pathway_sensitivity','priority_sensitivity'),
                                 ('h5_geo_contrasts','priority_geo'),
                                 ('h5_nhanes_validation','priority_survey')]:
            self.assertIn(archived,charts())
            self.assertNotIn(archived,menu)
            self.assertIn(current,menu)
        for key in ('Kim2013','Iyadurai2021','[candidate_comparison]'):
            self.assertNotIn(key,prompt)
    def test_wrong_claims(self):
        for value in ['[candidate_comparison]', 'four other candidates', '22/59 (39.3%)','1.50 per 3-PBA doubling','Wester et al. 2009']:
            with self.subTest(value=value):
                self.assertTrue(flags(value))
        for text in ['The hospital cohort [5].','One shared PubChem event [6].','The concentration doubled, ratio 1.50 [11].','Source [92].']:
            with self.assertRaises(ValueError):validate_citations(text)
        validate_citations('The hospital cohort [21]. Hepatocyte data [5].')
    def test_identifiers(self):
        catalog=source_registry()
        self.assertEqual(len(catalog),55)
        self.assertEqual(len({x['id'] for x in catalog.values()}),55)
        for i,name in [(4,'Wolansky'),(5,'Price'),(13,'Horton'),(21,'Cha'),(22,'Jacob')]:
            self.assertIn(name,catalog[i]['label'])
        for key,v in charts().items():
            if key.startswith(('h5_','audit5_','net5_')):
                self.assertTrue(all((ROOT/p).is_file() for p in v['tables']))
