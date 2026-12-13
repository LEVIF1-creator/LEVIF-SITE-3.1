from datetime import date
from collections import Counter
import math
def glass_lot_trace_missing_parent(rows):
    return sorted({r['parent'] for r in rows if r['parent']}-{r['id'] for r in rows})

def glass_resource_reservation_overlap(rows):
    return [[a['id'],b['id']] for i,a in enumerate(rows) for b in rows[i+1:] if a['resource']==b['resource'] and a['start']<b['end'] and b['start']<a['end']]

def glass_yield_adjusted_input_plan(target,yield_rate,pack):
    return math.ceil(target/yield_rate/pack)*pack

def metal_lot_trace_missing_parent(rows):
    return sorted({r['parent'] for r in rows if r['parent']}-{r['id'] for r in rows})

def metal_resource_reservation_overlap(rows):
    return [[a['id'],b['id']] for i,a in enumerate(rows) for b in rows[i+1:] if a['resource']==b['resource'] and a['start']<b['end'] and b['start']<a['end']]

def metal_yield_adjusted_input_plan(target,yield_rate,pack):
    return math.ceil(target/yield_rate/pack)*pack

def paper_lot_trace_missing_parent(rows):
    return sorted({r['parent'] for r in rows if r['parent']}-{r['id'] for r in rows})

def paper_resource_reservation_overlap(rows):
    return [[a['id'],b['id']] for i,a in enumerate(rows) for b in rows[i+1:] if a['resource']==b['resource'] and a['start']<b['end'] and b['start']<a['end']]

def paper_yield_adjusted_input_plan(target,yield_rate,pack):
    return math.ceil(target/yield_rate/pack)*pack

def leather_lot_trace_missing_parent(rows):
    return sorted({r['parent'] for r in rows if r['parent']}-{r['id'] for r in rows})

def leather_resource_reservation_overlap(rows):
    return [[a['id'],b['id']] for i,a in enumerate(rows) for b in rows[i+1:] if a['resource']==b['resource'] and a['start']<b['end'] and b['start']<a['end']]

def leather_yield_adjusted_input_plan(target,yield_rate,pack):
    return math.ceil(target/yield_rate/pack)*pack

def stone_lot_trace_missing_parent(rows):
    return sorted({r['parent'] for r in rows if r['parent']}-{r['id'] for r in rows})

def stone_resource_reservation_overlap(rows):
    return [[a['id'],b['id']] for i,a in enumerate(rows) for b in rows[i+1:] if a['resource']==b['resource'] and a['start']<b['end'] and b['start']<a['end']]

def stone_yield_adjusted_input_plan(target,yield_rate,pack):
    return math.ceil(target/yield_rate/pack)*pack

def rubber_lot_trace_missing_parent(rows):
    return sorted({r['parent'] for r in rows if r['parent']}-{r['id'] for r in rows})

def rubber_resource_reservation_overlap(rows):
    return [[a['id'],b['id']] for i,a in enumerate(rows) for b in rows[i+1:] if a['resource']==b['resource'] and a['start']<b['end'] and b['start']<a['end']]

def rubber_yield_adjusted_input_plan(target,yield_rate,pack):
    return math.ceil(target/yield_rate/pack)*pack

def copper_lot_trace_missing_parent(rows):
    return sorted({r['parent'] for r in rows if r['parent']}-{r['id'] for r in rows})

def copper_resource_reservation_overlap(rows):
    return [[a['id'],b['id']] for i,a in enumerate(rows) for b in rows[i+1:] if a['resource']==b['resource'] and a['start']<b['end'] and b['start']<a['end']]

def copper_yield_adjusted_input_plan(target,yield_rate,pack):
    return math.ceil(target/yield_rate/pack)*pack

def aluminium_lot_trace_missing_parent(rows):
    return sorted({r['parent'] for r in rows if r['parent']}-{r['id'] for r in rows})

def aluminium_resource_reservation_overlap(rows):
    return [[a['id'],b['id']] for i,a in enumerate(rows) for b in rows[i+1:] if a['resource']==b['resource'] and a['start']<b['end'] and b['start']<a['end']]

def aluminium_yield_adjusted_input_plan(target,yield_rate,pack):
    return math.ceil(target/yield_rate/pack)*pack

def steel_lot_trace_missing_parent(rows):
    return sorted({r['parent'] for r in rows if r['parent']}-{r['id'] for r in rows})

def steel_resource_reservation_overlap(rows):
    return [[a['id'],b['id']] for i,a in enumerate(rows) for b in rows[i+1:] if a['resource']==b['resource'] and a['start']<b['end'] and b['start']<a['end']]

def steel_yield_adjusted_input_plan(target,yield_rate,pack):
    return math.ceil(target/yield_rate/pack)*pack

def linen_lot_trace_missing_parent(rows):
    return sorted({r['parent'] for r in rows if r['parent']}-{r['id'] for r in rows})

def linen_resource_reservation_overlap(rows):
    return [[a['id'],b['id']] for i,a in enumerate(rows) for b in rows[i+1:] if a['resource']==b['resource'] and a['start']<b['end'] and b['start']<a['end']]

def linen_yield_adjusted_input_plan(target,yield_rate,pack):
    return math.ceil(target/yield_rate/pack)*pack

def wool_lot_trace_missing_parent(rows):
    return sorted({r['parent'] for r in rows if r['parent']}-{r['id'] for r in rows})

def wool_resource_reservation_overlap(rows):
    return [[a['id'],b['id']] for i,a in enumerate(rows) for b in rows[i+1:] if a['resource']==b['resource'] and a['start']<b['end'] and b['start']<a['end']]

def wool_yield_adjusted_input_plan(target,yield_rate,pack):
    return math.ceil(target/yield_rate/pack)*pack

def silk_lot_trace_missing_parent(rows):
    return sorted({r['parent'] for r in rows if r['parent']}-{r['id'] for r in rows})

def silk_resource_reservation_overlap(rows):
    return [[a['id'],b['id']] for i,a in enumerate(rows) for b in rows[i+1:] if a['resource']==b['resource'] and a['start']<b['end'] and b['start']<a['end']]

def silk_yield_adjusted_input_plan(target,yield_rate,pack):
    return math.ceil(target/yield_rate/pack)*pack

def cork_lot_trace_missing_parent(rows):
    return sorted({r['parent'] for r in rows if r['parent']}-{r['id'] for r in rows})

def cork_resource_reservation_overlap(rows):
    return [[a['id'],b['id']] for i,a in enumerate(rows) for b in rows[i+1:] if a['resource']==b['resource'] and a['start']<b['end'] and b['start']<a['end']]

def cork_yield_adjusted_input_plan(target,yield_rate,pack):
    return math.ceil(target/yield_rate/pack)*pack

def bamboo_lot_trace_missing_parent(rows):
    return sorted({r['parent'] for r in rows if r['parent']}-{r['id'] for r in rows})

def bamboo_resource_reservation_overlap(rows):
    return [[a['id'],b['id']] for i,a in enumerate(rows) for b in rows[i+1:] if a['resource']==b['resource'] and a['start']<b['end'] and b['start']<a['end']]

def bamboo_yield_adjusted_input_plan(target,yield_rate,pack):
    return math.ceil(target/yield_rate/pack)*pack

def plaster_lot_trace_missing_parent(rows):
    return sorted({r['parent'] for r in rows if r['parent']}-{r['id'] for r in rows})

def plaster_resource_reservation_overlap(rows):
    return [[a['id'],b['id']] for i,a in enumerate(rows) for b in rows[i+1:] if a['resource']==b['resource'] and a['start']<b['end'] and b['start']<a['end']]

def plaster_yield_adjusted_input_plan(target,yield_rate,pack):
    return math.ceil(target/yield_rate/pack)*pack

def wax_lot_trace_missing_parent(rows):
    return sorted({r['parent'] for r in rows if r['parent']}-{r['id'] for r in rows})

def wax_resource_reservation_overlap(rows):
    return [[a['id'],b['id']] for i,a in enumerate(rows) for b in rows[i+1:] if a['resource']==b['resource'] and a['start']<b['end'] and b['start']<a['end']]

def wax_yield_adjusted_input_plan(target,yield_rate,pack):
    return math.ceil(target/yield_rate/pack)*pack

SPECS=[["glass_lot_trace_missing_parent",[[{"id":"A","parent":"B"}]],["B"]],["glass_resource_reservation_overlap",[[{"id":"A","resource":"R","start":1,"end":3},{"id":"B","resource":"R","start":2,"end":4}]],[["A","B"]]],["glass_yield_adjusted_input_plan",[80,0.8,30],120],["metal_lot_trace_missing_parent",[[{"id":"A","parent":"B"}]],["B"]],["metal_resource_reservation_overlap",[[{"id":"A","resource":"R","start":1,"end":3},{"id":"B","resource":"R","start":2,"end":4}]],[["A","B"]]],["metal_yield_adjusted_input_plan",[80,0.8,30],120],["paper_lot_trace_missing_parent",[[{"id":"A","parent":"B"}]],["B"]],["paper_resource_reservation_overlap",[[{"id":"A","resource":"R","start":1,"end":3},{"id":"B","resource":"R","start":2,"end":4}]],[["A","B"]]],["paper_yield_adjusted_input_plan",[80,0.8,30],120],["leather_lot_trace_missing_parent",[[{"id":"A","parent":"B"}]],["B"]],["leather_resource_reservation_overlap",[[{"id":"A","resource":"R","start":1,"end":3},{"id":"B","resource":"R","start":2,"end":4}]],[["A","B"]]],["leather_yield_adjusted_input_plan",[80,0.8,30],120],["stone_lot_trace_missing_parent",[[{"id":"A","parent":"B"}]],["B"]],["stone_resource_reservation_overlap",[[{"id":"A","resource":"R","start":1,"end":3},{"id":"B","resource":"R","start":2,"end":4}]],[["A","B"]]],["stone_yield_adjusted_input_plan",[80,0.8,30],120],["rubber_lot_trace_missing_parent",[[{"id":"A","parent":"B"}]],["B"]],["rubber_resource_reservation_overlap",[[{"id":"A","resource":"R","start":1,"end":3},{"id":"B","resource":"R","start":2,"end":4}]],[["A","B"]]],["rubber_yield_adjusted_input_plan",[80,0.8,30],120],["copper_lot_trace_missing_parent",[[{"id":"A","parent":"B"}]],["B"]],["copper_resource_reservation_overlap",[[{"id":"A","resource":"R","start":1,"end":3},{"id":"B","resource":"R","start":2,"end":4}]],[["A","B"]]],["copper_yield_adjusted_input_plan",[80,0.8,30],120],["aluminium_lot_trace_missing_parent",[[{"id":"A","parent":"B"}]],["B"]],["aluminium_resource_reservation_overlap",[[{"id":"A","resource":"R","start":1,"end":3},{"id":"B","resource":"R","start":2,"end":4}]],[["A","B"]]],["aluminium_yield_adjusted_input_plan",[80,0.8,30],120],["steel_lot_trace_missing_parent",[[{"id":"A","parent":"B"}]],["B"]],["steel_resource_reservation_overlap",[[{"id":"A","resource":"R","start":1,"end":3},{"id":"B","resource":"R","start":2,"end":4}]],[["A","B"]]],["steel_yield_adjusted_input_plan",[80,0.8,30],120],["linen_lot_trace_missing_parent",[[{"id":"A","parent":"B"}]],["B"]],["linen_resource_reservation_overlap",[[{"id":"A","resource":"R","start":1,"end":3},{"id":"B","resource":"R","start":2,"end":4}]],[["A","B"]]],["linen_yield_adjusted_input_plan",[80,0.8,30],120],["wool_lot_trace_missing_parent",[[{"id":"A","parent":"B"}]],["B"]],["wool_resource_reservation_overlap",[[{"id":"A","resource":"R","start":1,"end":3},{"id":"B","resource":"R","start":2,"end":4}]],[["A","B"]]],["wool_yield_adjusted_input_plan",[80,0.8,30],120],["silk_lot_trace_missing_parent",[[{"id":"A","parent":"B"}]],["B"]],["silk_resource_reservation_overlap",[[{"id":"A","resource":"R","start":1,"end":3},{"id":"B","resource":"R","start":2,"end":4}]],[["A","B"]]],["silk_yield_adjusted_input_plan",[80,0.8,30],120],["cork_lot_trace_missing_parent",[[{"id":"A","parent":"B"}]],["B"]],["cork_resource_reservation_overlap",[[{"id":"A","resource":"R","start":1,"end":3},{"id":"B","resource":"R","start":2,"end":4}]],[["A","B"]]],["cork_yield_adjusted_input_plan",[80,0.8,30],120],["bamboo_lot_trace_missing_parent",[[{"id":"A","parent":"B"}]],["B"]],["bamboo_resource_reservation_overlap",[[{"id":"A","resource":"R","start":1,"end":3},{"id":"B","resource":"R","start":2,"end":4}]],[["A","B"]]],["bamboo_yield_adjusted_input_plan",[80,0.8,30],120],["plaster_lot_trace_missing_parent",[[{"id":"A","parent":"B"}]],["B"]],["plaster_resource_reservation_overlap",[[{"id":"A","resource":"R","start":1,"end":3},{"id":"B","resource":"R","start":2,"end":4}]],[["A","B"]]],["plaster_yield_adjusted_input_plan",[80,0.8,30],120],["wax_lot_trace_missing_parent",[[{"id":"A","parent":"B"}]],["B"]],["wax_resource_reservation_overlap",[[{"id":"A","resource":"R","start":1,"end":3},{"id":"B","resource":"R","start":2,"end":4}]],[["A","B"]]],["wax_yield_adjusted_input_plan",[80,0.8,30],120]]
