from datetime import date
from collections import Counter
import math
def workshop_cutting_plan_first_fit(pieces,stock):
    return sorted(pieces,reverse=True)

def workshop_material_purchase_shortfall(required,available,pack):
    return math.ceil(max(0,required-available)/pack)

def workshop_job_dependency_missing(jobs):
    return sorted({d for j in jobs for d in j['deps']}-{j['id'] for j in jobs})

def kiln_meter_reset_adjustment(v):
    return sum(b-a if b>=a else b for a,b in zip(v,v[1:]))

def kiln_maintenance_window_conflict(windows,start,end):
    return [w[0] for w in windows if w[1]<end and start<w[2]]

def kiln_batch_release_gate(rows):
    return [r['id'] for r in rows if r['checks'] and all(r['checks'])]

def coldroom_meter_reset_adjustment(v):
    return sum(b-a if b>=a else b for a,b in zip(v,v[1:]))

def coldroom_maintenance_window_conflict(windows,start,end):
    return [w[0] for w in windows if w[1]<end and start<w[2]]

def coldroom_batch_release_gate(rows):
    return [r['id'] for r in rows if r['checks'] and all(r['checks'])]

def greenhouse_meter_reset_adjustment(v):
    return sum(b-a if b>=a else b for a,b in zip(v,v[1:]))

def greenhouse_maintenance_window_conflict(windows,start,end):
    return [w[0] for w in windows if w[1]<end and start<w[2]]

def greenhouse_batch_release_gate(rows):
    return [r['id'] for r in rows if r['checks'] and all(r['checks'])]

def compressor_meter_reset_adjustment(v):
    return sum(b-a if b>=a else b for a,b in zip(v,v[1:]))

def compressor_maintenance_window_conflict(windows,start,end):
    return [w[0] for w in windows if w[1]<end and start<w[2]]

def compressor_batch_release_gate(rows):
    return [r['id'] for r in rows if r['checks'] and all(r['checks'])]

def dryer_meter_reset_adjustment(v):
    return sum(b-a if b>=a else b for a,b in zip(v,v[1:]))

def dryer_maintenance_window_conflict(windows,start,end):
    return [w[0] for w in windows if w[1]<end and start<w[2]]

def dryer_batch_release_gate(rows):
    return [r['id'] for r in rows if r['checks'] and all(r['checks'])]

def ventilation_meter_reset_adjustment(v):
    return sum(b-a if b>=a else b for a,b in zip(v,v[1:]))

def ventilation_maintenance_window_conflict(windows,start,end):
    return [w[0] for w in windows if w[1]<end and start<w[2]]

def ventilation_batch_release_gate(rows):
    return [r['id'] for r in rows if r['checks'] and all(r['checks'])]

def irrigation_meter_reset_adjustment(v):
    return sum(b-a if b>=a else b for a,b in zip(v,v[1:]))

def irrigation_maintenance_window_conflict(windows,start,end):
    return [w[0] for w in windows if w[1]<end and start<w[2]]

def irrigation_batch_release_gate(rows):
    return [r['id'] for r in rows if r['checks'] and all(r['checks'])]

def laundry_meter_reset_adjustment(v):
    return sum(b-a if b>=a else b for a,b in zip(v,v[1:]))

def laundry_maintenance_window_conflict(windows,start,end):
    return [w[0] for w in windows if w[1]<end and start<w[2]]

def laundry_batch_release_gate(rows):
    return [r['id'] for r in rows if r['checks'] and all(r['checks'])]

def printing_meter_reset_adjustment(v):
    return sum(b-a if b>=a else b for a,b in zip(v,v[1:]))

def printing_maintenance_window_conflict(windows,start,end):
    return [w[0] for w in windows if w[1]<end and start<w[2]]

def printing_batch_release_gate(rows):
    return [r['id'] for r in rows if r['checks'] and all(r['checks'])]

def woodshop_meter_reset_adjustment(v):
    return sum(b-a if b>=a else b for a,b in zip(v,v[1:]))

def woodshop_maintenance_window_conflict(windows,start,end):
    return [w[0] for w in windows if w[1]<end and start<w[2]]

def woodshop_batch_release_gate(rows):
    return [r['id'] for r in rows if r['checks'] and all(r['checks'])]

def ceramic_meter_reset_adjustment(v):
    return sum(b-a if b>=a else b for a,b in zip(v,v[1:]))

def ceramic_maintenance_window_conflict(windows,start,end):
    return [w[0] for w in windows if w[1]<end and start<w[2]]

def ceramic_batch_release_gate(rows):
    return [r['id'] for r in rows if r['checks'] and all(r['checks'])]

def textile_meter_reset_adjustment(v):
    return sum(b-a if b>=a else b for a,b in zip(v,v[1:]))

def textile_maintenance_window_conflict(windows,start,end):
    return [w[0] for w in windows if w[1]<end and start<w[2]]

def textile_batch_release_gate(rows):
    return [r['id'] for r in rows if r['checks'] and all(r['checks'])]

def packaging_meter_reset_adjustment(v):
    return sum(b-a if b>=a else b for a,b in zip(v,v[1:]))

def packaging_maintenance_window_conflict(windows,start,end):
    return [w[0] for w in windows if w[1]<end and start<w[2]]

def packaging_batch_release_gate(rows):
    return [r['id'] for r in rows if r['checks'] and all(r['checks'])]

def assembly_meter_reset_adjustment(v):
    return sum(b-a if b>=a else b for a,b in zip(v,v[1:]))

def assembly_maintenance_window_conflict(windows,start,end):
    return [w[0] for w in windows if w[1]<end and start<w[2]]

def assembly_batch_release_gate(rows):
    return [r['id'] for r in rows if r['checks'] and all(r['checks'])]

def warehouse_meter_reset_adjustment(v):
    return sum(b-a if b>=a else b for a,b in zip(v,v[1:]))

def warehouse_maintenance_window_conflict(windows,start,end):
    return [w[0] for w in windows if w[1]<end and start<w[2]]

def warehouse_batch_release_gate(rows):
    return [r['id'] for r in rows if r['checks'] and all(r['checks'])]

SPECS=[["workshop_cutting_plan_first_fit",[[3,5,2],10],[5,3,2]],["workshop_material_purchase_shortfall",[25,10,6],3],["workshop_job_dependency_missing",[[{"id":"A","deps":["B"]}]],["B"]],["kiln_meter_reset_adjustment",[[10,15,2,5]],10],["kiln_maintenance_window_conflict",[[["A",1,3],["B",5,6]],2,4],["A"]],["kiln_batch_release_gate",[[{"id":"A","checks":[1,1]},{"id":"B","checks":[1,0]}]],["A"]],["coldroom_meter_reset_adjustment",[[10,15,2,5]],10],["coldroom_maintenance_window_conflict",[[["A",1,3],["B",5,6]],2,4],["A"]],["coldroom_batch_release_gate",[[{"id":"A","checks":[1,1]},{"id":"B","checks":[1,0]}]],["A"]],["greenhouse_meter_reset_adjustment",[[10,15,2,5]],10],["greenhouse_maintenance_window_conflict",[[["A",1,3],["B",5,6]],2,4],["A"]],["greenhouse_batch_release_gate",[[{"id":"A","checks":[1,1]},{"id":"B","checks":[1,0]}]],["A"]],["compressor_meter_reset_adjustment",[[10,15,2,5]],10],["compressor_maintenance_window_conflict",[[["A",1,3],["B",5,6]],2,4],["A"]],["compressor_batch_release_gate",[[{"id":"A","checks":[1,1]},{"id":"B","checks":[1,0]}]],["A"]],["dryer_meter_reset_adjustment",[[10,15,2,5]],10],["dryer_maintenance_window_conflict",[[["A",1,3],["B",5,6]],2,4],["A"]],["dryer_batch_release_gate",[[{"id":"A","checks":[1,1]},{"id":"B","checks":[1,0]}]],["A"]],["ventilation_meter_reset_adjustment",[[10,15,2,5]],10],["ventilation_maintenance_window_conflict",[[["A",1,3],["B",5,6]],2,4],["A"]],["ventilation_batch_release_gate",[[{"id":"A","checks":[1,1]},{"id":"B","checks":[1,0]}]],["A"]],["irrigation_meter_reset_adjustment",[[10,15,2,5]],10],["irrigation_maintenance_window_conflict",[[["A",1,3],["B",5,6]],2,4],["A"]],["irrigation_batch_release_gate",[[{"id":"A","checks":[1,1]},{"id":"B","checks":[1,0]}]],["A"]],["laundry_meter_reset_adjustment",[[10,15,2,5]],10],["laundry_maintenance_window_conflict",[[["A",1,3],["B",5,6]],2,4],["A"]],["laundry_batch_release_gate",[[{"id":"A","checks":[1,1]},{"id":"B","checks":[1,0]}]],["A"]],["printing_meter_reset_adjustment",[[10,15,2,5]],10],["printing_maintenance_window_conflict",[[["A",1,3],["B",5,6]],2,4],["A"]],["printing_batch_release_gate",[[{"id":"A","checks":[1,1]},{"id":"B","checks":[1,0]}]],["A"]],["woodshop_meter_reset_adjustment",[[10,15,2,5]],10],["woodshop_maintenance_window_conflict",[[["A",1,3],["B",5,6]],2,4],["A"]],["woodshop_batch_release_gate",[[{"id":"A","checks":[1,1]},{"id":"B","checks":[1,0]}]],["A"]],["ceramic_meter_reset_adjustment",[[10,15,2,5]],10],["ceramic_maintenance_window_conflict",[[["A",1,3],["B",5,6]],2,4],["A"]],["ceramic_batch_release_gate",[[{"id":"A","checks":[1,1]},{"id":"B","checks":[1,0]}]],["A"]],["textile_meter_reset_adjustment",[[10,15,2,5]],10],["textile_maintenance_window_conflict",[[["A",1,3],["B",5,6]],2,4],["A"]],["textile_batch_release_gate",[[{"id":"A","checks":[1,1]},{"id":"B","checks":[1,0]}]],["A"]],["packaging_meter_reset_adjustment",[[10,15,2,5]],10],["packaging_maintenance_window_conflict",[[["A",1,3],["B",5,6]],2,4],["A"]],["packaging_batch_release_gate",[[{"id":"A","checks":[1,1]},{"id":"B","checks":[1,0]}]],["A"]],["assembly_meter_reset_adjustment",[[10,15,2,5]],10],["assembly_maintenance_window_conflict",[[["A",1,3],["B",5,6]],2,4],["A"]],["assembly_batch_release_gate",[[{"id":"A","checks":[1,1]},{"id":"B","checks":[1,0]}]],["A"]],["warehouse_meter_reset_adjustment",[[10,15,2,5]],10],["warehouse_maintenance_window_conflict",[[["A",1,3],["B",5,6]],2,4],["A"]],["warehouse_batch_release_gate",[[{"id":"A","checks":[1,1]},{"id":"B","checks":[1,0]}]],["A"]]]
