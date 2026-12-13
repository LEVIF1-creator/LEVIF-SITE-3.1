from datetime import date
from collections import Counter
import math
def contract_gap(required,signed):
    return sorted(set(required)-set(signed))

def license_expiry(rows,today):
    return [r['id'] for r in rows if r['expiry']<=today]

def serial_duplicates(serials):
    return sorted(k for k,v in Counter(serials).items() if v>1)

def asset_location(assets,zone):
    return [a['id'] for a in assets if a['zone']==zone]

def service_frequency(visits,days):
    return visits/days

def warranty_reserve(units,rate,cost):
    return units*rate*cost

def supplier_lead_variation(days):
    return max(days)-min(days)

def minimum_order_gap(qty,minimum):
    return max(0,minimum-qty)

def container_fill(volumes,capacity):
    return sum(volumes)/capacity

def packing_cost(boxes,unit,tape):
    return boxes*unit+tape

def return_credit(items):
    return sum(x['qty']*x['credit'] for x in items)

def dispatch_cutoff(orders,cutoff):
    return [o['id'] for o in orders if o['time']<=cutoff]

def route_distance_budget(legs,limit):
    return limit-sum(legs)

def vehicle_availability(fleet):
    return [v['id'] for v in fleet if v['ready'] and not v['reserved']]

def rental_deposit(value,fraction,minimum):
    return max(minimum,value*fraction)

def rental_late_fee(days,grace,rate):
    return max(0,days-grace)*rate

def material_offcut(length,cuts):
    return length-sum(cuts)

def fabric_area(width,length,rolls):
    return width*length*rolls

def paint_coverage(area,coats,coverage):
    return area*coats/coverage

def tile_quantity(area,tile_area,waste):
    return math.ceil(area/tile_area*(1+waste))

def concrete_volume(length,width,depth):
    return length*width*depth

def fastener_quantity(panels,per_panel,spares):
    return panels*per_panel+spares

def lighting_energy(watts,hours,count):
    return watts*hours*count/1000

def water_storage(inflow,outflow,initial):
    return initial+sum(inflow)-sum(outflow)

def rainfall_average(stations):
    return sum(stations)/len(stations)

def compost_mass(inputs,loss):
    return sum(inputs)*(1-loss)

def recovery_value(materials):
    return sum(x['mass']*x['unit_value'] for x in materials)

def inspection_coverage(checked,total):
    return len(set(checked))/total

def calibration_drift(reference,observed):
    return observed-reference

def measurement_bias(pairs):
    return sum(b-a for a,b in pairs)/len(pairs)

def sample_rejection(samples):
    return [s['id'] for s in samples if not s['valid']]

def audit_action_due(actions,today):
    return [a['id'] for a in actions if not a['done'] and a['due']<=today]

def incident_resolution(opened,closed):
    return closed/opened

def support_load(agents,tickets):
    return tickets/agents

def appointment_no_show(booked,missed):
    return missed/booked

def booking_revenue(bookings):
    return sum(b['price'] for b in bookings if b['confirmed'])

def class_capacity(classes):
    return sum(c['capacity']-c['enrolled'] for c in classes)

def course_progress(completed,required):
    return len(set(completed)&set(required))/len(set(required))

def certificate_missing(people,certified):
    return sorted(set(people)-set(certified))

def volunteer_hours(shifts):
    return sum(s['hours'] for s in shifts)

def donation_average(donations):
    return sum(donations)/len(donations)

def event_budget_gap(budget,expenses):
    return budget-sum(expenses)

def seat_allocation(requests,capacity):
    return requests[:capacity]

def publication_calendar_gap(planned,published):
    return sorted(set(planned)-set(published))

def media_storage(files):
    return sum(f['bytes'] for f in files)

def translation_cost(words,rate,review):
    return words*rate+review

def print_run_cost(setup,units,unit):
    return setup+units*unit

def archive_box_count(documents,per_box):
    return math.ceil(documents/per_box)

SPECS=[["contract_gap",[["A","B"],["A"]],["B"]],["license_expiry",[[{"id":"A","expiry":"2026-01-01"}],"2026-02-01"],["A"]],["serial_duplicates",[["A","A","B"]],["A"]],["asset_location",[[{"id":"A","zone":"Z"}],"Z"],["A"]],["service_frequency",[10,20],0.5],["warranty_reserve",[100,0.05,20],100],["supplier_lead_variation",[[2,5,3]],3],["minimum_order_gap",[4,10],6],["container_fill",[[2,3],10],0.5],["packing_cost",[10,2,5],25],["return_credit",[[{"qty":2,"credit":10}]],20],["dispatch_cutoff",[[{"id":"A","time":"09:00"}],"12:00"],["A"]],["route_distance_budget",[[10,20],50],20],["vehicle_availability",[[{"id":"A","ready":True,"reserved":False}]],["A"]],["rental_deposit",[100,0.2,30],30],["rental_late_fee",[5,2,10],30],["material_offcut",[100,[20,30]],50],["fabric_area",[2,10,3],60],["paint_coverage",[100,2,10],20],["tile_quantity",[10,1,0.1],11],["concrete_volume",[10,2,0.5],10],["fastener_quantity",[10,4,5],45],["lighting_energy",[100,10,2],2],["water_storage",[[10],[5],20],25],["rainfall_average",[[10,20]],15],["compost_mass",[[10,30],0.25],30],["recovery_value",[[{"mass":10,"unit_value":2}]],20],["inspection_coverage",[["A","B"],4],0.5],["calibration_drift",[100,102],2],["measurement_bias",[[[1,2],[3,4]]],1],["sample_rejection",[[{"id":"A","valid":False}]],["A"]],["audit_action_due",[[{"id":"A","done":False,"due":"2026-01-01"}],"2026-02-01"],["A"]],["incident_resolution",[10,8],0.8],["support_load",[5,20],4],["appointment_no_show",[100,10],0.1],["booking_revenue",[[{"price":20,"confirmed":True}]],20],["class_capacity",[[{"capacity":20,"enrolled":15}]],5],["course_progress",[["A"],["A","B"]],0.5],["certificate_missing",[["A","B"],["B"]],["A"]],["volunteer_hours",[[{"hours":3},{"hours":2}]],5],["donation_average",[[10,30]],20],["event_budget_gap",[100,[20,30]],50],["seat_allocation",[["A","B"],1],["A"]],["publication_calendar_gap",[["A","B"],["A"]],["B"]],["media_storage",[[{"bytes":100},{"bytes":200}]],300],["translation_cost",[100,0.1,5],15],["print_run_cost",[20,100,0.5],70],["archive_box_count",[101,50],3]]
