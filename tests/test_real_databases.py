"""Opt-in: isolated synthetic runs on an actual PostgreSQL and MongoDB pair.

Set REPAIRDESK_RUN_DB_TESTS=1 and both database URLs to local test services.
No drop, truncate or delete operations on another run's data.
"""

import os
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from threading import Barrier
from uuid import uuid4

import pytest
from pymongo import MongoClient
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from repairdesk.domain import Call
from repairdesk.fixtures import demo_cases
from repairdesk.language import extractor
from repairdesk.persistence.mongo import deliver
from repairdesk.persistence.repository import BookingRepository
from repairdesk.settings import Settings
from repairdesk.workflow import create_graph

pytestmark = pytest.mark.integration


@pytest.fixture()
def real_run():
    # Read the user's private .env, without echoing either service URL.
    cfg = Settings.from_environment()
    if os.getenv("REPAIRDESK_RUN_DB_TESTS") != "1":
        pytest.skip("set REPAIRDESK_RUN_DB_TESTS=1 to enable real-service tests")
    if not cfg.database_url or not cfg.mongo_uri:
        pytest.fail("real-service tests require both configured database URLs")
    repo = BookingRepository(cfg.database_url, "qa-" + uuid4().hex)
    try:
        repo.seed(date(2030, 5, 2))
        yield repo, cfg.mongo_uri
    finally:
        repo.close()


def _handle(graph, event):
    return graph.invoke({"call": event.model_dump()})["result"]


def test_required_cases_and_real_projections(real_run):
    repo, uri = real_run
    graph = create_graph(repo, extractor("offline"))
    events = demo_cases()
    assert len(repo.schedule(ledger=True)) == 10
    assert repo.schedule() == []
    with repo.engine.connect() as conn:
        for table, expected in [
            ("rd_customers", 14),
            ("rd_technicians", 3),
            ("rd_visits", 10),
            ("rd_waitlist", 4),
        ]:
            sql = text(f"SELECT count(*) FROM {table} WHERE run_id = :r")
            assert conn.execute(sql, {"r": repo.run_id}).scalar_one() == expected
    documents = [_handle(graph, event) for event, _ in events]
    assert [d["action"] for d in documents] == [want for _, want in events]
    dispatch = repo.schedule()
    assert [(d["tech_id"], d["slot"], d["visit_id"]) for d in dispatch] == [
        ("T1", "16:00", "W01"),
        ("T2", "11:00", "V06"),
    ]
    assert len(repo.schedule(ledger=True)) == 10
    assert len(repo.documents(pending_only=True)) == 10
    # Replay the same cancellation: it must not promote the waitlist twice.
    assert _handle(graph, events[8][0]) == documents[8]
    assert documents[8]["backfill"]["customer_id"] == "C11"
    with pytest.raises(ValueError, match="different payload"):
        _handle(graph, events[8][0].model_copy(update={"key": "1"}))
    handoffs = deliver(repo, uri)
    assert len(handoffs) == 8
    assert repo.documents(pending_only=True) == []
    assert deliver(repo, uri) == handoffs
    with MongoClient(uri, serverSelectionTimeoutMS=3000) as mongo:
        logs = mongo.repairdesk_v2.calls
        assert logs.count_documents({"run_id": repo.run_id}) == 10
        urgent = logs.find_one({"run_id": repo.run_id, "action": "urgent"})
        assert urgent["human_handoff"] and urgent["reason"]
        assert "burning smell" in urgent["input"]["reply"]
        assert urgent["transcript"]
        optout_repeat = _handle(
            graph,
            Call(
                visit_id="V10",
                event_id="after-optout",
                key="1",
                reply="AC noisy; near Main Gate; 11:00",
            ),
        )
        assert optout_repeat["action"] == "suppressed"
        assert optout_repeat["transcript"] == []


def test_two_writers_and_physical_unique_constraint(real_run):
    repo, _ = real_run
    gate = Barrier(2)

    def try_slot(v):
        graph = create_graph(repo, extractor("offline"))
        e = Call(visit_id=v, event_id="race-" + v, key="3", reply="AC noisy; near gate; 14:00")
        gate.wait(timeout=20)
        return _handle(graph, e)["action"]

    with ThreadPoolExecutor(max_workers=2) as pool:
        got = list(pool.map(try_slot, ["V09", "V10"]))
    assert sorted(got) == ["rescheduled", "slot_full"]
    taken = [s for s in repo.schedule(ledger=True) if s["tech_id"] == "T3" and s["slot"] == "14:00"]
    assert len(taken) == 1
    # Even bypassing policy at this test boundary cannot double-reserve.
    with pytest.raises(IntegrityError) as collision:
        with repo.engine.begin() as conn:
            # This distinct visit has no reservation, so the only conflict is the slot.
            conn.execute(
                text(
                    "INSERT INTO rd_visits(run_id,visit_id,customer_id,tech_id,status) "
                    "VALUES (:r, 'TEST-UNASSIGNED', 'C14', 'T3', 'reserved')"
                ),
                {"r": repo.run_id},
            )
            conn.execute(
                text(
                    "INSERT INTO rd_schedule(run_id,tech_id,slot,visit_id) "
                    "VALUES (:r, 'T3', '14:00', 'TEST-UNASSIGNED')"
                ),
                {"r": repo.run_id},
            )
    assert collision.value.orig.diag.constraint_name == "rd_schedule_pkey"


def test_interrupted_mongo_publication_is_idempotent(real_run):
    repo, uri = real_run
    graph = create_graph(repo, extractor("offline"))
    e, _ = demo_cases()[0]
    _handle(graph, e)
    doc = repo.documents(pending_only=True)[0]
    # Crash between successful Mongo upsert and SQL delivered flag.
    with MongoClient(uri, serverSelectionTimeoutMS=3000) as m:
        calls = m.repairdesk_v2.calls
        key = f"{repo.run_id}:{e.event_id}"
        calls.replace_one({"_id": key}, {"_id": key, **doc}, upsert=True)
        assert len(repo.documents(pending_only=True)) == 1
        assert len(deliver(repo, uri)) == 1
        assert len(deliver(repo, uri)) == 1
        assert calls.count_documents({"run_id": repo.run_id}) == 1
        assert not repo.documents(pending_only=True)
