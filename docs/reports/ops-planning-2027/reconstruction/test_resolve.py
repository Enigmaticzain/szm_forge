"""Challenge selection at the boundary between specialist data and effective annual briefs."""
import unittest
from unittest.mock import patch

import resolve as loc


class Locations(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.library = loc.Index()
        cls.data = loc.register.build()
        cls.hosts = loc.current.inventory()

    def rotor(self):
        return loc.resolve(self.library,self.data,self.hosts,'W37-11')

    def test_specific_method_and_wrong_comparator(self):
        result = self.rotor()
        self.assertIn('Inertia.mo',result['upstream']['SRC-0209']['source'])
        self.assertEqual(len(result['stages']),10)
        item = self.library.cases['W37-11'][0]['selection']
        with patch.dict(item,text=item['text'].replace('EXP-0251','EXP-0117')), self.assertRaises(ValueError):
            self.rotor()

    def test_unknown_step_and_aggregate_source_cannot_replace_override(self):
        entry = self.data['cases']['W37-11']
        with patch.dict(entry):
            entry.pop('module')
            with self.assertRaisesRegex(ValueError,'Wrong term, symbol or file'):
                self.rotor()
        stage = self.library.cases['W37-11'][-1]
        with patch.dict(self.library.guides['forge-'+stage['track']],step=''), self.assertRaises(ValueError):
            self.rotor()

    def test_held_comparison_cannot_reappear(self):
        name = next(iter(loc.annual.handoff.HELD))
        item = self.library.cases[name][0]['selection']
        with patch.dict(item, text=item['text']+' SRC-0209'), self.assertRaisesRegex(ValueError,'Unmapped'):
            loc.resolve(self.library,self.data,self.hosts,name)


if __name__=='__main__':
    unittest.main()
