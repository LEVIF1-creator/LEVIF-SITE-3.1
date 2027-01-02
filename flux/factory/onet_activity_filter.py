"""Conservative, read-only O*NET activity study filter; no automatic admission."""
import re
SCOPE={'11','13','15','25','27','41','43'}
ACTION=re.compile(r'^(?:calculate|compare|compile|verify|review|reconcile|maintain|record|prepare|analy[sz]e|organize|classify|sort|track|summarize|tabulate|check|update|document|collect)\b',re.I)
DATA=re.compile(r'\b(?:records?|reports?|documents?|files?|data|statistics|inventor(?:y|ies)|schedules?|invoices?|quantit(?:y|ies)|budgets?|costs?|totals?|counts?|deadlines?|registr(?:y|ies)|logs?)\b',re.I)
EXCLUDE=re.compile(r'\b(?:militar\w*|weapon\w*|munition\w*|missile\w*|explosi\w*|combat\w*|targeting|drone\w*|armed|police|security|surveillance|credential\w*|password\w*|vulnerabilit\w*|malware|cyberattack|medical\w*|patient\w*|hospital\w*|clinica\w*|surg\w*|drug\w*|prescri\w*|health\w*|legal\w*|laws?|litigation|attorney\w*|tax\w*|invest\w*|trading|securit\w*|bank\w*|credit\w*|loan\w*|insurance|mortgage\w*|pension\w*|payroll|personnel|employees?|student\w*|workers?|person\w*|customer\w*|client\w*|hire|hiring|recruit\w*|salary|wage\w*|politic\w*|government|aviation|aircraft|airline|flight|nuclear|chemical\w*|hazard\w*|machin\w*|equipment|operate|operation of|install\w*|repair\w*|maintain equipment|actuate|control system|sell|purchase|payment\w*|authorize|approve|disapprove|send|submit|order|place order|negotiate|execute|transmit|dispatch|risk assessment|regulatory|compliance|safety|food safety|gambl\w*|casino|wager\w*|fire\w*|rescue\w*|emergency|railroad|railway|transportation of|maritime)\b',re.I)
CODE=re.compile(r'\d{2}-\d{4}\.\d{2}')
def clean(x):return ' '.join(x.split())
def candidate(o,t):
 text=clean(t['Task']);context=' '.join((o['Title'],o['Description'],text));return t['Task Type']=='Core' and o['O*NET-SOC Code'][:2] in SCOPE and bool(ACTION.search(text) and DATA.search(text) and not EXCLUDE.search(context))
