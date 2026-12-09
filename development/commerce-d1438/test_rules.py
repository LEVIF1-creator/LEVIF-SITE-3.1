import unittest
from rules import evaluate
class CommerceTests(unittest.TestCase):
    def test_rules(self):
        now="2026-12-09T12:00:00+00:00"; past="2026-12-08T12:00:00+00:00"; future="2026-12-10T12:00:00+00:00"
        cases=[
        (1,dict(paid=True,prepared=False,now=now,deadline=past),"prepared",True),
        (2,dict(items=[10,20],shipping=2,tax=0,discount=0,total=31,tolerance=0),"total",32),
        (3,dict(delivered=False,estimated=future,promised=past,now=now),"delivered",True),
        (4,dict(handed_over=True,tracking=""),"tracking","ABC"),
        (5,dict(physical=10,reserved=2,allocated=2,advertised=7),"advertised",6),
        (6,dict(available=2,confirmed_inbound=0,daily_demand=2,lead_days=3,safety_stock=1),"available",7),
        (7,dict(parent_exists=True,active=True,price=None,sku="A"),"price",10),
        (8,dict(image=False,description=True,variant_valid=True,required_attributes_complete=True),"image",True),
        (9,dict(revenue=10,discount=2,fees=1,direct_cost=5,minimum_margin=3),"minimum_margin",2),
        (10,dict(same_currency=True,same_tax_basis=True,same_quantity=True,price_a=10,price_b=12,tolerance=1),"price_b",11),
        (11,dict(received=True,inspected=False,now=now,deadline=past),"inspected",True),
        (12,dict(refunded=5,planned=6,paid=10,return_required=False,return_confirmed=False),"planned",5),
        (13,dict(volume=100,minimum_volume=10,reason_count=20,threshold=.1),"reason_count",10),
        (14,dict(open=True,urgent=True,now=now,deadline=future),"urgent",False),
        (15,dict(rating=1,low_rating=2,personal_data_flag=False),"rating",3),
        (16,dict(rejected=1,accepted=9,submitted=10),"submitted",10),
        (17,dict(gross=100,refunds=10,fees=5,statement=80,tolerance=0),"statement",85),
        (18,dict(received=False,estimated=future,required_by=now),"received",True),
        (19,dict(window_start=past,now=now,window_end=future,consent=True,purchased=False,already_contacted=False),"consent",False),
        (20,dict(previous_visits=100,current_visits=100,minimum_volume=10,previous_orders=10,current_orders=5,tolerance_bps=100),"current_orders",9)]
        for rule,row,key,value in cases:
            with self.subTest(rule=rule):
                self.assertIs(evaluate(rule,row),True)
                if rule==16:row.update(rejected=0,accepted=10)
                else:row[key]=value
                self.assertIs(evaluate(rule,row),False)
    def test_noncomparable(self):
        with self.assertRaises(ValueError):evaluate(10,dict(same_currency=False))
if __name__=="__main__":unittest.main()
