"""FLUX D1438: read-only business rules. Normalized input, no external writes."""
from decimal import Decimal
from datetime import datetime
def money(x): return Decimal(str(x))
def date(x):
    d=datetime.fromisoformat(x)
    if d.tzinfo is None: raise ValueError("Timezone required")
    return d
def evaluate(rule, r):
    m=lambda k:money(r[k])
    d=lambda k:date(r[k])
    if rule==1:return r['paid'] and not r['prepared'] and d('now')>d('deadline')
    if rule==2:return abs(sum(map(money,r['items']),Decimal(0))+m('shipping')+m('tax')-m('discount')-m('total'))>m('tolerance')
    if rule==3:return not r['delivered'] and (d('estimated')>d('promised') or d('now')>d('promised'))
    if rule==4:return r['handed_over'] and not r['tracking'].strip()
    if rule==5:return m('physical')-m('reserved')-m('allocated')<m('advertised')
    if rule==6:return m('available')+m('confirmed_inbound')<m('daily_demand')*m('lead_days')+m('safety_stock')
    if rule==7:return not r['parent_exists'] or (r['active'] and (r['price'] is None or not r['sku']))
    if rule==8:return not all(r[k] for k in ('image','description','variant_valid','required_attributes_complete'))
    if rule==9:return m('revenue')-m('discount')-m('fees')-m('direct_cost')<m('minimum_margin')
    if rule==10:
        if not (r['same_currency'] and r['same_tax_basis'] and r['same_quantity']):raise ValueError('Non comparable prices')
        return abs(m('price_a')-m('price_b'))>m('tolerance')
    if rule==11:return r['received'] and not r['inspected'] and d('now')>d('deadline')
    if rule==12:return m('refunded')+m('planned')>m('paid') or (r['return_required'] and not r['return_confirmed'])
    if rule==13:return m('volume')>=m('minimum_volume') and m('volume')>0 and m('reason_count')/m('volume')>m('threshold')
    if rule==14:return r['open'] and (r['urgent'] or d('now')>d('deadline'))
    if rule==15:return m('rating')<=m('low_rating') or r['personal_data_flag']
    if rule==16:return m('rejected')>0 or m('accepted')+m('rejected')!=m('submitted')
    if rule==17:return abs(m('gross')-m('refunds')-m('fees')-m('statement'))>m('tolerance')
    if rule==18:return not r['received'] and d('estimated')>d('required_by')
    if rule==19:return d('window_start')<=d('now')<=d('window_end') and r['consent'] and not r['purchased'] and not r['already_contacted']
    if rule==20:
        a,b=m('previous_visits'),m('current_visits')
        if min(a,b)<m('minimum_volume') or min(a,b)<=0:return False
        return (m('previous_orders')/a-m('current_orders')/b)*10000>m('tolerance_bps')
    raise ValueError('Unknown rule')
