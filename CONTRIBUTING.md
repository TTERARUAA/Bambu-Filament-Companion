# Contributing

- Use synthetic fixtures only. Do not attach real account, printer, spool, or cloud data.
- Add regression tests for changes to job identity, spool binding, estimates, ledger transitions, or cloud writes.
- Keep cloud writes guarded by fresh reads, explicit review/approval gates, post-write verification, and idempotent operation records.
- Never guess a physical spool from color/material when multiple spools match.
- Clearly mark experimental auth and telemetry; do not describe an unverified endpoint as supported.
- Preserve AGPL-3.0 notices and list third-party components and licenses.
- Run `python -m unittest discover -s . -p "test_*.py" -v` before submitting.
