import unittest
from esco_activity_filter import SKILL_TYPE,eligible
class Filter(unittest.TestCase):
 def test_high_precision_admin(self):
  occupation={'label':'Gestionnaire de production','description':'Organisation des documents et stocks.'}
  for label in ('classer des documents','calculer les coûts de conception','tenir des registres de stocks'):
   self.assertTrue(eligible({'label':label,'type':SKILL_TYPE},occupation),label)
 def test_knowledge_and_regulated_never_hint(self):
  safe={'label':'Gestionnaire économique','description':'Documents internes'}
  for label in ('gérer les comptes bancaires','analyser des données sur les jeux d’argent','tenir des registres pharmaceutiques','contrôler des documents officiels','contrôler des dispositifs de guidage de missiles','effectuer un paiement','gérer des données personnelles','traiter les preuves d’un dossier'):
   self.assertFalse(eligible({'label':label,'type':SKILL_TYPE},safe),label)
  self.assertFalse(eligible({'label':'gérer des stocks','type':None},safe))
  self.assertFalse(eligible({'label':'gérer des stocks','type':SKILL_TYPE},{'label':'Pharmacien','description':'Médicaments'}))
if __name__=='__main__':unittest.main()
