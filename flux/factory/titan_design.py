"""Admit actual supported utility contracts, not invented occupation variants."""
import hashlib
import build_utilities
import titan_queue

def seed(db):
    titan_queue.init(db)
    import titan_innovation
    titan_innovation.load_approved(db,build_utilities.PROGRAMS)
    for sku,spec in sorted(build_utilities.PROGRAMS.items()):
        header,columns,fixture,expected,body=spec
        titan_queue.enqueue(db,{
            "generator":"utility",
            "generator_version":hashlib.sha256(build_utilities.source(header,columns,body).encode()).hexdigest(),
            "functional_contract":body.strip(),
            "inputs":header.split(","),
            "outputs":columns.split(","),
            "acceptance_tests":{"fixture":fixture,"expected":expected}
        })
    import standalone_format as standalone
    if standalone.approved_contracts(db):
        titan_queue.enqueue(db,standalone.task_spec())
    return titan_queue.metrics(db)

