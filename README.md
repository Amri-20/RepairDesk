# RepairDesk

**Repair-visit confirmation in Hindi and English.** A three-agent LangGraph workflow receives a simulated phone response, extracts appointment details using LangChain, then confirms, reschedules, cancels or hands off the visit. It begins with **10 booked visits, 3 technicians and 4 opted-in waiting customers**. No phone numbers, real customers or calls are required.

[Agent flow](docs/agent-flow.svg) · [One-page integration design](docs/integration-design.pdf) · [3-minute demo](docs/demo.mp4) · [Eight case results](evidence/real-databases/eight-cases.json) · [Replayable database evidence](evidence/real-databases/README.md) · [Interview walkthrough](docs/review-guide.md)

## Start on Windows (Python 3.12)

Extract the **whole** ZIP. In PowerShell, open the directory containing `pyproject.toml`:

```powershell
$env:PYTHONUTF8 = "1"
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
if (!(Test-Path .env)) { Copy-Item .env.example .env }
.\.venv\Scripts\python.exe -m repairdesk demo --out runs\first
.\.venv\Scripts\python.exe -m repairdesk schedule --out runs\first
.\.venv\Scripts\python.exe -m pytest -q
```

No activation, Docker or API key is needed for this first run. Use an empty directory such as `runs\second` for a second demo: existing runs are **never overwritten**. After installing the package, `repairdesk` and `python -m repairdesk` are equivalent entry points in the venv. On Linux/macOS, use `python3.12 -m venv .venv` and `.venv/bin/python`.

The output shows the eight required decisions, a cancellation/backfill and one Hindi confirmation. For the sample dataset the dispatch list has **T1 16:00 W01** and **T2 11:00 V06**. The other reservations are held. The service day defaults to tomorrow in IST; use `--date YYYY-MM-DD` for reproducible output.

## Configuration

`.env.example` is the version-controlled reference. The private distribution ZIP also contains a **credential-free** `.env`; Git ignores it. Settings load `.env` from the working directory without overwriting environment variables. **Never commit or paste your tokens.** Run the commands from this repository root.

| Setting | Purpose |
|---|---|
| `REPAIRDESK_MODE` | `offline` runs the transparent deterministic LangChain extraction adapter; `live` calls the selected chat model. |
| `OPENAI_API_KEY`, `REPAIRDESK_MODEL` | Required for live extraction. Set the actual model/deployment ID supported by your provider. |
| `OPENAI_BASE_URL` | Optional OpenAI-compatible provider endpoint. Omit for the provider default. |
| `REPAIRDESK_DATABASE_URL`, `REPAIRDESK_MONGO_URI` | Must be set **together** for the real database profile. Empty selects a standalone SQLite simulation and JSON audit export. |
| `LANGSMITH_API_KEY`, `LANGSMITH_PROJECT` | Used only by the explicit synthetic sharing command; use the workspace's correct `LANGSMITH_ENDPOINT` and workspace ID if required. |
| `REPAIRDESK_RUN_DB_TESTS` | Set to `1` to run the opt-in tests against your disposable local PostgreSQL/MongoDB pair. |

**Live model:** set `REPAIRDESK_MODE=live`, `OPENAI_API_KEY` and `REPAIRDESK_MODEL` in your local `.env`. The provider must support JSON-schema structured outputs. Execute `call` or `demo`. LangChain runs a system/human prompt through `ChatOpenAI.with_structured_output(Details)`. The model has no SQL tool; missing fields, malformed output, disagreement with the original message, ambiguous availability and unknown costs cannot authorize dispatch. This optional mode may incur provider charges. Use only mock messages. Hosted provider inference was **not** run in the packaged verification; the actual client request/structured-response boundary is exercised with an offline HTTP fixture.

## Run a single call

```powershell
.\.venv\Scripts\python.exe -m repairdesk init --out runs\manual
.\.venv\Scripts\python.exe -m repairdesk call --out runs\manual --visit V09 --key 3 --reply "AC noisy; near Main Gate; 14:00" --event-id move-v09
.\.venv\Scripts\python.exe -m repairdesk schedule --out runs\manual --ledger
.\.venv\Scripts\python.exe -m repairdesk faq "What is the inspection charge?"
.\.venv\Scripts\python.exe -m repairdesk faq "How much will the repair cost?"
```

The reschedule moves V09 and refills the old slot for a preconfirmed waiting customer. Repeat the same event to see idempotent replay; a new input with the same ID is rejected. **Key 1** confirms, **2** cancels, **3** requests a new time. Omit `--key` for no answer. Supported exact starts are 09:00, 11:00, 14:00 and 16:00 IST. Key 1 alone never authorizes dispatch.

## PostgreSQL and MongoDB profile

With Docker Desktop and Compose v2 installed:

```powershell
docker compose up -d --wait
```

Uncomment both `REPAIRDESK_DATABASE_URL` and `REPAIRDESK_MONGO_URI` **example values** in `.env` (remove the earlier empty definitions). The ports are loopback-only. Run:

```powershell
.\.venv\Scripts\python.exe -m repairdesk demo --out runs\db
$env:REPAIRDESK_RUN_DB_TESTS = "1"
.\.venv\Scripts\python.exe -m pytest -q
```

Use only disposable local databases. Each simulation has a unique run ID and represents an independent service day; rows from earlier runs are preserved. To switch back to offline data, clear both database URLs in `.env` and remove the DB-tests flag from the shell.

- **PostgreSQL** owns customers and opt-outs, visits, technicians, waitlist priority and consent, call responses, the appointment grid, and a durable transactional outbox. The run-row lock serializes updates within this service day, and the schedule primary key prevents two appointments for one technician/slot. Location, traffic optimization and cross-day production scheduling are out of scope.
- **MongoDB** stores variable-length transcripts, typed extraction JSON, source references and one-line decision reasons in `repairdesk_v2.calls`. A service outage cannot reverse a committed booking. After Mongo recovers, `python -m repairdesk sync --out runs/db` replays pending outbox events using stable document IDs. A retry after an upsert does not create a duplicate.
- [SQLAlchemy schema](src/repairdesk/persistence/schema.py), [PostgreSQL DDL](queries/schema.sql), [dispatch SQL](queries/tomorrow_schedule.sql), [Mongo handoff filter](queries/handoffs.mongosh.js), [one saved document](evidence/real-databases/mongo-urgent.json).

To inspect the two stores from PowerShell:

```powershell
$run = (Get-Content runs\db\run.json | ConvertFrom-Json).run_id
$day = (Get-Content runs\db\run.json | ConvertFrom-Json).service_date
Get-Content queries\tomorrow_schedule.sql -Raw | docker compose exec -T postgres psql -U repair -d repairdesk -v run_id=$run -v service_date=$day
docker compose exec -T mongo mongosh --quiet --eval "db.getSiblingDB('repairdesk_v2').calls.find({run_id:'$run',human_handoff:true},{_id:0,event_id:1,action:1,reason:1}).toArray()"
```

Use `docker compose stop` after review. The evidence was generated with actual local PostgreSQL and MongoDB processes; Docker itself is not being claimed as the tested runtime.

## Graph and knowledge sources

The [flow diagram](docs/agent-flow.svg) and [source](src/repairdesk/workflow.py) show conditional routing. Calling handles the keypad, deduplication and prior opt-outs. Details collects problem, landmark and preference; dialect coverage is intentionally limited in deterministic mode. Decision alone can mutate a reservation. Urgent, unavailable, vague or unsupported cases get a durable human-handoff record; this is not a claim that a person was notified or resolved the case. Unanswered calls do not silently free customer slots.

A small [mock FAQ & price list](src/repairdesk/resources/knowledge.json) supplies answer passages. The retriever ranks normalized lexical features and abstains when confidence, scope or uniqueness is inadequate; the answer quotes the retrieved passage and cites its ID. This bounded extractive RAG path is deliberately independent of the extraction model. The service can quote a mock inspection fee but never extrapolates a total repair bill.

## Two LangSmith traces for this version

Put your key in private `.env`, not in the shell command history or public repository. Then run:

```powershell
.\.venv\Scripts\python.exe -m repairdesk trace --share-synthetic
```

This is an **explicit opt-in to upload and publicly share exactly two synthetic runs**: a bilingual confirmation succeeds, and an unknown visit genuinely raises an exception. A correctly routed human handoff is not the failed trace. The command validates each run's error status and supplies **both session and trace IDs** when sharing. It prints separate `success:` and `failed:` share links. A deprecation notice from the pinned SDK's compatibility methods is not by itself an error. If workspace sharing is disabled, permission must be resolved by the account owner; do not substitute made-up links. Open both public links signed out before sending. The old VisitDesk links refer to a different implementation, not this one.

## Evidence and submission

| Required case | Outcome |
|---|---|
| 7 / wrong key | `invalid_key` |
| No answer | `no_answer` |
| Confirms then not at home | `absent` |
| “After lunch, maybe” | `unclear` |
| Already occupied time | `slot_full` |
| Burning smell | `urgent` |
| Unknown repair cost | `unknown_answer` |
| Do not call again | `opt_out` |

[Recorded results](evidence/real-databases/eight-cases.json) include real observed and expected decisions. [10 labeled Hindi/English examples](data/training.jsonl) use the same `Details` schema; no fine-tuning performed. [Database integration tests](tests/test_real_databases.py) exercise real concurrent scheduling and outbox recovery. [Verification summary](evidence/verification.md) records exact tested modes and limitations.

Before submission, personally review the code and demo, publish a reviewer-accessible repository and video, generate two new hosted traces, test every shared link and reply to the original Shramii email with your full name. Code, tests, documentation and media were AI-assisted with GPT-6.2 Astra; the applicant is responsible for understanding and explaining the work. No recruitment email or repository publication occurs automatically.
