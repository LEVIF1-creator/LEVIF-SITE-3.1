import unittest
import automations017 as a
class BusinessValidation(unittest.TestCase):
    def test_invalid_business_inputs(self):
        cases=[(a.water_loss,(10,11)),(a.scrap_rate,(0,0)),(a.route_load,([-1],10)),(a.temperature_excursions,([],10,1)),(a.calibration_schedule,('2026-02-01',30,'2026-01-01')),(a.rental_charge,(-1,20,0)),(a.solar_yield,(1,0)),(a.equipment_utilization,(11,10)),(a.quote_margin,(0,1)),(a.packaging_volume,(0,1,1,1)),(a.payment_allocation,(10,[-1])),(a.batch_mix,({'A':0},))]
        for fn,args in cases:
            with self.subTest(fn=fn.__name__):
                with self.assertRaises(ValueError):fn(*args)
