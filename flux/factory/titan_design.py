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
    import format_registry as formats
    approved=formats.approved_contracts(db)
    for version,sku in approved.items():
        format_module=formats.module_for_sku(sku)
        if format_module and format_module.version()==version:
            titan_queue.enqueue(db,format_module.task_spec())
    return titan_queue.metrics(db)

