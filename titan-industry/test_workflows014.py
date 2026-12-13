import unittest
from workflows014 import textile_balance,loan_conflicts
class Workflows014Tests(unittest.TestCase):
    def test_mass(self):
        self.assertEqual(textile_balance(100,50,40,10)['recovery_percent'],'90.00')
        self.assertFalse(textile_balance(100,50,40,5)['balanced'])
        with self.assertRaises(ValueError):textile_balance(100,-1,0,0)
    def test_loan(self):
        r={'asset':'M1','start':'2026-12-13','end':'2026-12-15'}
        self.assertFalse(loan_conflicts(r,[{**r,'id':'L1'}])['available'])
        self.assertTrue(loan_conflicts(r,[{**r,'id':'L2','start':'2026-12-15','end':'2026-12-16'}])['available'])
