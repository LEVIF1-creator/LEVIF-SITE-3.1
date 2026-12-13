import ast,json,hashlib
from pathlib import Path
ROOT=Path(__file__).parent
def inventory():
    seen={}
    collisions=[]
    for p in sorted(ROOT.glob('automations[0-9][0-9][0-9].py')):
        for n in ast.parse(p.read_text()).body:
            if isinstance(n,ast.FunctionDef):
                name=n.name
                n.name='execute'
                # Preserve constants and operators; remove argument naming differences.
                names={a.arg:f'arg{i}' for i,a in enumerate(n.args.args)}
                for node in ast.walk(n):
                    if isinstance(node,ast.arg) and node.arg in names:node.arg=names[node.arg]
                    elif isinstance(node,ast.Name) and node.id in names:node.id=names[node.id]
                key=hashlib.sha256(ast.dump(n,include_attributes=False).encode()).hexdigest()
                if key in seen:collisions.append({'first':seen[key],'duplicate':name,'file':p.name})
                else:seen[key]=name
    return {'distinct_ast':len(seen),'exact_body_collisions':collisions}
if __name__=='__main__':
    report=inventory()
    Path('functional-audit.json').write_text(json.dumps(report,indent=2))
    print(json.dumps(report))
