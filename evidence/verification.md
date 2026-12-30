# Verification: RepairDesk 2.0

**Recorded December 30, 2026.** All data in this project is synthetic. These are functional checks, not production model accuracy or customer outcomes.

| Check | Result |
|---|---|
| Python 3.12 offline suite | **47 passed, 3 skipped**. Only the opt-in real-database tests skipped. |
| Full PostgreSQL 16.2 + MongoDB Community 7.0.16 suite | **50 passed** on frozen code. Both services ran locally on loopback; Docker Compose itself was not used in this verification. |
| Required behavior | **8/8** observed outcomes matched; two additional calls exercised cancellation/backfill and Hindi confirmation. |
| Dispatch | T1 16:00 W01 (preconfirmed waiting customer), T2 11:00 V06 (Hindi confirmation). Eight holds are excluded. |
| Contention and recovery | Competing requests cannot claim the same slot. Both the transaction and the database uniqueness constraint were exercised. Retrying delivery after Mongo upsert does not duplicate audit documents. |
| Configuration and packaging | Keyless installable package, pinned main dependencies, case-insensitive/Unicode text fixtures, .env precedence checked, packaged FAQ resources import outside the source tree. Secret fields in the distributed .env and .env.example are blank. |
| LangChain model adapter | Real chat client, prompt and JSON-schema response path exercised with an **offline mock HTTP transport**. No hosted inference, cost or downstream production-accuracy claim. |
| LangSmith | Local callback exports below represent real graph success/failure. Both parameters required for SDK sharing (session ID + trace ID), result/error validation, and SQLite disposal before publication were independently checked without sending data. **No hosted v2 links are claimed here.** |
| Developer checks | Ruff lint and format checks passed. One-page PDF rendered and visually reviewed. Demo duration **180 seconds**. |

[Real database outputs](real-databases/README.md) • [actual local success tree](local-traces/success.json) • [actual local failure tree](local-traces/failed.json).

**Reproduce:** follow the Windows commands in the [README](../README.md). Run the opt-in real database profile for the full suite. The explicit trace-sharing command creates two hosted v2 links only with your authorized LangSmith account and synthetic data. Do not send older implementation traces as v2 evidence.
