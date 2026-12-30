"""Recoverable projection. A publish failure leaves the PostgreSQL outbox pending."""

from pymongo import MongoClient


def deliver(repo, uri):
    with MongoClient(uri, serverSelectionTimeoutMS=5000) as client:
        calls = client["repairdesk_v2"]["calls"]
        calls.create_index([("run_id", 1), ("human_handoff", 1)])
        for doc in repo.documents(pending_only=True):
            key = f"{repo.run_id}:{doc['event_id']}"
            calls.replace_one({"_id": key}, {"_id": key, **doc}, upsert=True)
            repo.mark_delivered(doc["event_id"])
        return list(
            calls.find(
                {"run_id": repo.run_id, "human_handoff": True},
                {"_id": 0, "event_id": 1, "action": 1, "reason": 1},
            ).sort("event_id", 1)
        )
