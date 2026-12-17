import unittest
from editorial_audit import flags
from compose import tables, packet
from manuscript import blocks

class EditorialTests(unittest.TestCase):
    def test_warnings(self):
        self.assertIn('wrong_unit',flags('Seven psychiatric-term connections.'))
        self.assertIn('excluded_databases',flags('Removing both leaves one, corresponding to REV3L.'))
        self.assertIn('disease_ids_as_pairs',flags('2 of 5 candidate pairs'))
        self.assertIn('wrong_unit',flags('The direct CTD disease overlap was zero.'))
        self.assertIn('excluded_databases',flags('Without EPA and PubChem, REV3L survived.'))
        self.assertIn('model_or_inference',flags('Both intervals include zero, so there was no interaction.'))
        self.assertFalse(flags('Both confidence intervals include zero.'))

    def test_english_table(self):
        self.assertIn('Pyrethrins + Peppermint oil',str(tables()['candidates']))
        self.assertNotRegex(str(tables()),'[가-힣]')

    def test_brackets_and_missing_links(self):
        plan=dict(title='T',short='S',overview=['A'],sections=[dict(heading='B')],references='Sources',labels={'[1]':'Study'})
        self.assertEqual(blocks(plan,[[['P','Results [1].']]])[-1][0],'REF')
        with self.assertRaises(ValueError):blocks(plan,[[['P','Study [L2] [1].']]])

    def test_instructions(self):
        for term in ('CYP3A4','disease IDs','English','NCT03617926','visibility','repeated'):
            self.assertIn(term,packet('plan'))
