# Production gate

All agent output remains advisory. No automatic application or publication.

Required before enabling any generator adapter: verified factory entrypoint, isolated output directory, deterministic tests, duplicate ID check, archive integrity check, secret scan, existing catalogue preservation, explicit review and rollback. Record exact input/output hashes and test logs. Never run shell commands from agent output. No Stripe or Make writes.

The continuous worker checks Ollama /api/ps before starting work. This is only a conservative availability heuristic; it cannot guarantee RIKO priority or prevent races. A shared cross-factory scheduler and real load tests are required before concurrent production. The worker may remain idle if a model stays loaded. No Windows service or automatic startup is installed.
