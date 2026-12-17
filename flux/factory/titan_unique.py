"""Conservative structural duplicate audit; never deletes or merges products."""
import ast,hashlib
from collections import defaultdict

def signature(body):
    tree=ast.parse(body.strip())
    # Ignore source formatting and comments, retain literals and identifiers.
    return hashlib.sha256(ast.dump(tree,include_attributes=False).encode()).hexdigest()

def audit(programs):
    groups=defaultdict(list)
    for sku,(header,columns,fixture,expected,body) in sorted(programs.items()):
        groups[(tuple(header.split(",")),tuple(columns.split(",")),signature(body))].append(sku)
    duplicates=[v for v in groups.values() if len(v)>1]
    return {"registered":len(programs),"structurally_distinct":len(groups),"duplicate_groups":duplicates,"semantic_equivalence_proven":False,"deleted":0}
