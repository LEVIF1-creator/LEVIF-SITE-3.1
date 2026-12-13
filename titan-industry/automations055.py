from datetime import date
from collections import Counter
import math
def bakery_lot_trace_missing_parent(rows):
    return sorted({r['parent'] for r in rows if r['parent']}-{r['id'] for r in rows})

def bakery_resource_reservation_overlap(rows):
    return [[a['id'],b['id']] for i,a in enumerate(rows) for b in rows[i+1:] if a['resource']==b['resource'] and a['start']<b['end'] and b['start']<a['end']]

def bakery_yield_adjusted_input_plan(target,yield_rate,pack):
    return math.ceil(target/yield_rate/pack)*pack

def brewery_lot_trace_missing_parent(rows):
    return sorted({r['parent'] for r in rows if r['parent']}-{r['id'] for r in rows})

def brewery_resource_reservation_overlap(rows):
    return [[a['id'],b['id']] for i,a in enumerate(rows) for b in rows[i+1:] if a['resource']==b['resource'] and a['start']<b['end'] and b['start']<a['end']]

def brewery_yield_adjusted_input_plan(target,yield_rate,pack):
    return math.ceil(target/yield_rate/pack)*pack

def dairy_lot_trace_missing_parent(rows):
    return sorted({r['parent'] for r in rows if r['parent']}-{r['id'] for r in rows})

def dairy_resource_reservation_overlap(rows):
    return [[a['id'],b['id']] for i,a in enumerate(rows) for b in rows[i+1:] if a['resource']==b['resource'] and a['start']<b['end'] and b['start']<a['end']]

def dairy_yield_adjusted_input_plan(target,yield_rate,pack):
    return math.ceil(target/yield_rate/pack)*pack

def roastery_lot_trace_missing_parent(rows):
    return sorted({r['parent'] for r in rows if r['parent']}-{r['id'] for r in rows})

def roastery_resource_reservation_overlap(rows):
    return [[a['id'],b['id']] for i,a in enumerate(rows) for b in rows[i+1:] if a['resource']==b['resource'] and a['start']<b['end'] and b['start']<a['end']]

def roastery_yield_adjusted_input_plan(target,yield_rate,pack):
    return math.ceil(target/yield_rate/pack)*pack

def orchard_lot_trace_missing_parent(rows):
    return sorted({r['parent'] for r in rows if r['parent']}-{r['id'] for r in rows})

def orchard_resource_reservation_overlap(rows):
    return [[a['id'],b['id']] for i,a in enumerate(rows) for b in rows[i+1:] if a['resource']==b['resource'] and a['start']<b['end'] and b['start']<a['end']]

def orchard_yield_adjusted_input_plan(target,yield_rate,pack):
    return math.ceil(target/yield_rate/pack)*pack

def nursery_lot_trace_missing_parent(rows):
    return sorted({r['parent'] for r in rows if r['parent']}-{r['id'] for r in rows})

def nursery_resource_reservation_overlap(rows):
    return [[a['id'],b['id']] for i,a in enumerate(rows) for b in rows[i+1:] if a['resource']==b['resource'] and a['start']<b['end'] and b['start']<a['end']]

def nursery_yield_adjusted_input_plan(target,yield_rate,pack):
    return math.ceil(target/yield_rate/pack)*pack

def florist_lot_trace_missing_parent(rows):
    return sorted({r['parent'] for r in rows if r['parent']}-{r['id'] for r in rows})

def florist_resource_reservation_overlap(rows):
    return [[a['id'],b['id']] for i,a in enumerate(rows) for b in rows[i+1:] if a['resource']==b['resource'] and a['start']<b['end'] and b['start']<a['end']]

def florist_yield_adjusted_input_plan(target,yield_rate,pack):
    return math.ceil(target/yield_rate/pack)*pack

def bookshop_lot_trace_missing_parent(rows):
    return sorted({r['parent'] for r in rows if r['parent']}-{r['id'] for r in rows})

def bookshop_resource_reservation_overlap(rows):
    return [[a['id'],b['id']] for i,a in enumerate(rows) for b in rows[i+1:] if a['resource']==b['resource'] and a['start']<b['end'] and b['start']<a['end']]

def bookshop_yield_adjusted_input_plan(target,yield_rate,pack):
    return math.ceil(target/yield_rate/pack)*pack

def repairshop_lot_trace_missing_parent(rows):
    return sorted({r['parent'] for r in rows if r['parent']}-{r['id'] for r in rows})

def repairshop_resource_reservation_overlap(rows):
    return [[a['id'],b['id']] for i,a in enumerate(rows) for b in rows[i+1:] if a['resource']==b['resource'] and a['start']<b['end'] and b['start']<a['end']]

def repairshop_yield_adjusted_input_plan(target,yield_rate,pack):
    return math.ceil(target/yield_rate/pack)*pack

def tailor_lot_trace_missing_parent(rows):
    return sorted({r['parent'] for r in rows if r['parent']}-{r['id'] for r in rows})

def tailor_resource_reservation_overlap(rows):
    return [[a['id'],b['id']] for i,a in enumerate(rows) for b in rows[i+1:] if a['resource']==b['resource'] and a['start']<b['end'] and b['start']<a['end']]

def tailor_yield_adjusted_input_plan(target,yield_rate,pack):
    return math.ceil(target/yield_rate/pack)*pack

def shoemaker_lot_trace_missing_parent(rows):
    return sorted({r['parent'] for r in rows if r['parent']}-{r['id'] for r in rows})

def shoemaker_resource_reservation_overlap(rows):
    return [[a['id'],b['id']] for i,a in enumerate(rows) for b in rows[i+1:] if a['resource']==b['resource'] and a['start']<b['end'] and b['start']<a['end']]

def shoemaker_yield_adjusted_input_plan(target,yield_rate,pack):
    return math.ceil(target/yield_rate/pack)*pack

def pottery_lot_trace_missing_parent(rows):
    return sorted({r['parent'] for r in rows if r['parent']}-{r['id'] for r in rows})

def pottery_resource_reservation_overlap(rows):
    return [[a['id'],b['id']] for i,a in enumerate(rows) for b in rows[i+1:] if a['resource']==b['resource'] and a['start']<b['end'] and b['start']<a['end']]

def pottery_yield_adjusted_input_plan(target,yield_rate,pack):
    return math.ceil(target/yield_rate/pack)*pack

def foundry_lot_trace_missing_parent(rows):
    return sorted({r['parent'] for r in rows if r['parent']}-{r['id'] for r in rows})

def foundry_resource_reservation_overlap(rows):
    return [[a['id'],b['id']] for i,a in enumerate(rows) for b in rows[i+1:] if a['resource']==b['resource'] and a['start']<b['end'] and b['start']<a['end']]

def foundry_yield_adjusted_input_plan(target,yield_rate,pack):
    return math.ceil(target/yield_rate/pack)*pack

def weaving_lot_trace_missing_parent(rows):
    return sorted({r['parent'] for r in rows if r['parent']}-{r['id'] for r in rows})

def weaving_resource_reservation_overlap(rows):
    return [[a['id'],b['id']] for i,a in enumerate(rows) for b in rows[i+1:] if a['resource']==b['resource'] and a['start']<b['end'] and b['start']<a['end']]

def weaving_yield_adjusted_input_plan(target,yield_rate,pack):
    return math.ceil(target/yield_rate/pack)*pack

def engraving_lot_trace_missing_parent(rows):
    return sorted({r['parent'] for r in rows if r['parent']}-{r['id'] for r in rows})

def engraving_resource_reservation_overlap(rows):
    return [[a['id'],b['id']] for i,a in enumerate(rows) for b in rows[i+1:] if a['resource']==b['resource'] and a['start']<b['end'] and b['start']<a['end']]

def engraving_yield_adjusted_input_plan(target,yield_rate,pack):
    return math.ceil(target/yield_rate/pack)*pack

def framing_lot_trace_missing_parent(rows):
    return sorted({r['parent'] for r in rows if r['parent']}-{r['id'] for r in rows})

def framing_resource_reservation_overlap(rows):
    return [[a['id'],b['id']] for i,a in enumerate(rows) for b in rows[i+1:] if a['resource']==b['resource'] and a['start']<b['end'] and b['start']<a['end']]

def framing_yield_adjusted_input_plan(target,yield_rate,pack):
    return math.ceil(target/yield_rate/pack)*pack

SPECS=[["bakery_lot_trace_missing_parent",[[{"id":"A","parent":"B"}]],["B"]],["bakery_resource_reservation_overlap",[[{"id":"A","resource":"R","start":1,"end":3},{"id":"B","resource":"R","start":2,"end":4}]],[["A","B"]]],["bakery_yield_adjusted_input_plan",[80,0.8,30],120],["brewery_lot_trace_missing_parent",[[{"id":"A","parent":"B"}]],["B"]],["brewery_resource_reservation_overlap",[[{"id":"A","resource":"R","start":1,"end":3},{"id":"B","resource":"R","start":2,"end":4}]],[["A","B"]]],["brewery_yield_adjusted_input_plan",[80,0.8,30],120],["dairy_lot_trace_missing_parent",[[{"id":"A","parent":"B"}]],["B"]],["dairy_resource_reservation_overlap",[[{"id":"A","resource":"R","start":1,"end":3},{"id":"B","resource":"R","start":2,"end":4}]],[["A","B"]]],["dairy_yield_adjusted_input_plan",[80,0.8,30],120],["roastery_lot_trace_missing_parent",[[{"id":"A","parent":"B"}]],["B"]],["roastery_resource_reservation_overlap",[[{"id":"A","resource":"R","start":1,"end":3},{"id":"B","resource":"R","start":2,"end":4}]],[["A","B"]]],["roastery_yield_adjusted_input_plan",[80,0.8,30],120],["orchard_lot_trace_missing_parent",[[{"id":"A","parent":"B"}]],["B"]],["orchard_resource_reservation_overlap",[[{"id":"A","resource":"R","start":1,"end":3},{"id":"B","resource":"R","start":2,"end":4}]],[["A","B"]]],["orchard_yield_adjusted_input_plan",[80,0.8,30],120],["nursery_lot_trace_missing_parent",[[{"id":"A","parent":"B"}]],["B"]],["nursery_resource_reservation_overlap",[[{"id":"A","resource":"R","start":1,"end":3},{"id":"B","resource":"R","start":2,"end":4}]],[["A","B"]]],["nursery_yield_adjusted_input_plan",[80,0.8,30],120],["florist_lot_trace_missing_parent",[[{"id":"A","parent":"B"}]],["B"]],["florist_resource_reservation_overlap",[[{"id":"A","resource":"R","start":1,"end":3},{"id":"B","resource":"R","start":2,"end":4}]],[["A","B"]]],["florist_yield_adjusted_input_plan",[80,0.8,30],120],["bookshop_lot_trace_missing_parent",[[{"id":"A","parent":"B"}]],["B"]],["bookshop_resource_reservation_overlap",[[{"id":"A","resource":"R","start":1,"end":3},{"id":"B","resource":"R","start":2,"end":4}]],[["A","B"]]],["bookshop_yield_adjusted_input_plan",[80,0.8,30],120],["repairshop_lot_trace_missing_parent",[[{"id":"A","parent":"B"}]],["B"]],["repairshop_resource_reservation_overlap",[[{"id":"A","resource":"R","start":1,"end":3},{"id":"B","resource":"R","start":2,"end":4}]],[["A","B"]]],["repairshop_yield_adjusted_input_plan",[80,0.8,30],120],["tailor_lot_trace_missing_parent",[[{"id":"A","parent":"B"}]],["B"]],["tailor_resource_reservation_overlap",[[{"id":"A","resource":"R","start":1,"end":3},{"id":"B","resource":"R","start":2,"end":4}]],[["A","B"]]],["tailor_yield_adjusted_input_plan",[80,0.8,30],120],["shoemaker_lot_trace_missing_parent",[[{"id":"A","parent":"B"}]],["B"]],["shoemaker_resource_reservation_overlap",[[{"id":"A","resource":"R","start":1,"end":3},{"id":"B","resource":"R","start":2,"end":4}]],[["A","B"]]],["shoemaker_yield_adjusted_input_plan",[80,0.8,30],120],["pottery_lot_trace_missing_parent",[[{"id":"A","parent":"B"}]],["B"]],["pottery_resource_reservation_overlap",[[{"id":"A","resource":"R","start":1,"end":3},{"id":"B","resource":"R","start":2,"end":4}]],[["A","B"]]],["pottery_yield_adjusted_input_plan",[80,0.8,30],120],["foundry_lot_trace_missing_parent",[[{"id":"A","parent":"B"}]],["B"]],["foundry_resource_reservation_overlap",[[{"id":"A","resource":"R","start":1,"end":3},{"id":"B","resource":"R","start":2,"end":4}]],[["A","B"]]],["foundry_yield_adjusted_input_plan",[80,0.8,30],120],["weaving_lot_trace_missing_parent",[[{"id":"A","parent":"B"}]],["B"]],["weaving_resource_reservation_overlap",[[{"id":"A","resource":"R","start":1,"end":3},{"id":"B","resource":"R","start":2,"end":4}]],[["A","B"]]],["weaving_yield_adjusted_input_plan",[80,0.8,30],120],["engraving_lot_trace_missing_parent",[[{"id":"A","parent":"B"}]],["B"]],["engraving_resource_reservation_overlap",[[{"id":"A","resource":"R","start":1,"end":3},{"id":"B","resource":"R","start":2,"end":4}]],[["A","B"]]],["engraving_yield_adjusted_input_plan",[80,0.8,30],120],["framing_lot_trace_missing_parent",[[{"id":"A","parent":"B"}]],["B"]],["framing_resource_reservation_overlap",[[{"id":"A","resource":"R","start":1,"end":3},{"id":"B","resource":"R","start":2,"end":4}]],[["A","B"]]],["framing_yield_adjusted_input_plan",[80,0.8,30],120]]
