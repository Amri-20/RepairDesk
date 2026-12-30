# Recorded PostgreSQL + MongoDB run

These are the outputs of a synthetic `python -m repairdesk demo` with service date **2026-12-31**, executed with real loopback PostgreSQL 16.2 and MongoDB Community 7.0.16 and the offline extractor. No people were called, and no hosted model or external tracing account was used in this evidence. Local server processes were used for verification (not Docker Compose).

- `run.json`: service date, run ID, SQL backend and language mode.
- `eight-cases.json`: all eight required inputs and observed decisions.
- `dispatch.json`: the two visits actually authorized for dispatch. `reservations.json` includes eight additional held slots; these are **not** dispatch assignments.
- `decisions.json`: decision reasons, structured details and transcripts for all ten events (SQL outbox).
- `mongo-urgent.json`: a document actually retrieved from MongoDB with `find_one`. `mongo-handoffs.json` is the actual handoff query.
- `verification.json`: SQL and MongoDB query/row evidence, versions and CLI output from this same run. The SQL visit count after cancellation is 11: the cancelled visit remains in history and the waitlist replacement adds one visit, while the occupied-slot count is 10.

The opt-in tests in `tests/test_real_databases.py` additionally check a replay and conflicting reuse of one event ID, two concurrent writes racing for one technician's slot, a database uniqueness constraint, and recovery after a Mongo write succeeds but SQL's delivered flag has not been marked. Each test seeds a unique synthetic run; none drops, truncates or deletes a service database.
