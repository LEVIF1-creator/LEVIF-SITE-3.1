"""Trusted independent format contracts sharing TITAN's existing production queue."""
import standalone_format as app
import standalone_web as web
import standalone_catalogue as catalogue

MODULES={m.KIND:m for m in (app,web,catalogue)}
KINDS=frozenset(MODULES)
GENERATORS=frozenset(m.GENERATOR for m in MODULES.values())
SKUS={m.SKU:m for m in MODULES.values()}
CASES={app.KIND:12,web.KIND:web.CASES,catalogue.KIND:catalogue.CASES}

def module(kind):
    return MODULES[kind]

def compiler(kind):
    return module(kind).compile_spec

def module_for_task(spec):
    if not isinstance(spec,dict):return None
    return next((m for m in MODULES.values() if spec==m.task_spec()),None)

def approved_contracts(db):
    import titan_innovation
    titan_innovation.init(db)
    return {m.version():m.SKU for m in MODULES.values() if m.verified_identity(db)}

def module_for_sku(sku):
    return SKUS.get(sku)
