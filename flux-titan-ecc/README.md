# FLUX TITAN — ECC integration gate

Source candidate: https://github.com/affaan-m/ECC
Status: discovery; no upstream code executed or imported yet.

## Constraints
Additive only. No changes to existing catalogue, payments, Make accounts or public deployment. No automatic execution of model-generated commands. Local Ollama only by default. Preserve upstream license and pin a reviewed commit before import.

## Integration gates
1. Inventory local factory entrypoints, Python version, Ollama models, CPU/RAM/GPU, queues and existing tests.
2. Review upstream license, agent prompts, hooks, dependencies and external endpoints; disable unreviewed hooks.
3. Map reviewed agent roles to existing generators. Model output is advisory and must pass deterministic checks.
4. Run offline pilot on copies of representative Python, Make and web products. No production writes.
5. Measure wall time, memory, success rate, defects and duplicate rate against baseline.
6. Enable bounded queues, retries, logs, restart recovery and human approval for publication.
7. Promote only after reproducible tests and rollback verification.

No claim of autonomous operation until end-to-end local validation.
