"""FLUX TITAN — Contrôle de numérotation des factures, signé LEVIF.
Python 3.9+, sans dépendances. Usage: python invoice-sequence-v2.py factures.csv
CSV UTF-8: serie,numero (entier positif). Les bornes observées ne prouvent pas
l'exhaustivité comptable. Aucun fichier source modifié.
Tests: python invoice-sequence-v2.py --self-test
"""
import argparse
import csv
import json
import re
import sys
import unittest
from collections import Counter, defaultdict

def audit(rows):
    groups = defaultdict(Counter)
    invalid = []
    for line, row in enumerate(rows, 2):
        series = (row.get("serie") or "").strip()
        number = (row.get("numero") or "").strip()
        if not series or not re.fullmatch(r"[0-9]{1,18}", number) or int(number) < 1:
            invalid.append(line)
            continue
        groups[series][int(number)] += 1
    reports = []
    for series, counts in sorted(groups.items()):
        numbers = sorted(counts)
        gaps = [{"de": a+1, "a": b-1, "nombre": b-a-1}
                for a,b in zip(numbers, numbers[1:]) if b-a>1]
        reports.append({"serie": series, "min": numbers[0], "max": numbers[-1],
                        "distinctes": len(numbers), "doublons": [
                            {"numero": n, "occurrences": counts[n]} for n in numbers if counts[n]>1],
                        "ruptures": gaps, "manquantes": sum(g["nombre"] for g in gaps)})
    return {"series": reports, "lignes_invalides": invalid,
            "limite": "Contrôle des intervalles observés uniquement; pas de certification comptable."}

class Tests(unittest.TestCase):
    def test_gaps_duplicates(self):
        r=audit([{"serie":"A","numero":n} for n in ["1","4","4","5"]])
        self.assertEqual(r["series"][0]["manquantes"],2)
        self.assertEqual(r["series"][0]["doublons"],[{"numero":4,"occurrences":2}])
    def test_series(self):
        self.assertEqual(len(audit([{"serie":s,"numero":"1"} for s in ["A","B"]])["series"]),2)
    def test_invalid(self):
        self.assertEqual(audit([{"serie":"A","numero":"-1"},{"serie":"","numero":"2"}])["lignes_invalides"],[2,3])
    def test_large_gap(self):
        self.assertEqual(audit([{"serie":"A","numero":n} for n in ["1","999999999999999999"]])["series"][0]["manquantes"],999999999999999997)
    def test_empty(self):
        self.assertEqual(audit([])["series"],[])

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("csv",nargs="?")
    p.add_argument("--self-test",action="store_true")
    args=p.parse_args()
    if args.self_test:
        return 0 if unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Tests)).wasSuccessful() else 1
    if not args.csv:
        p.error("CSV requis")
    try:
        with open(args.csv,encoding="utf-8-sig",newline="") as f:
            reader=csv.DictReader(f)
            if not reader.fieldnames or not {"serie","numero"}.issubset(reader.fieldnames):
                raise ValueError("Colonnes serie et numero requises")
            result=audit(reader)
        print(json.dumps(result,ensure_ascii=True,indent=2))
        return 1 if result["lignes_invalides"] or any(s["doublons"] or s["ruptures"] for s in result["series"]) else 0
    except (OSError,ValueError,csv.Error) as e:
        print(str(e),file=sys.stderr)
        return 2

if __name__=="__main__":
    sys.exit(main())
