"""Explicit synthetic tracing; errors and safety handoffs are intentionally different."""

import os
import time
import uuid
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

from langchain_core.tracers.langchain import wait_for_all_tracers
from langsmith import Client, tracing_context

from .fixtures import demo_cases
from .language import extractor
from .persistence.repository import BookingRepository
from .workflow import create_graph


def share_verified(client, project, run_id, failed):
    """Use both coordinates. A shared link is not an internal authenticated run URL."""
    run = client.read_run(run_id)
    if bool(run.error) != failed:
        raise ValueError("Remote trace status does not match the expected execution")
    project_id = run.session_id or client.read_project(project_name=project).id
    return client.share_run(run_id, session_id=project_id, trace_id=run.trace_id)


def publish_synthetic():
    if not os.getenv("LANGSMITH_API_KEY"):
        raise ValueError("Set LANGSMITH_API_KEY in your local .env; do not share your key")
    project = os.getenv("LANGSMITH_PROJECT") or "repairdesk-v2-synthetic"
    client = Client()
    ids = {label: uuid.uuid4() for label in ("success", "failed")}
    try:
        with TemporaryDirectory() as tmp:
            repo = BookingRepository.local(Path(tmp) / "trace.sqlite", uuid.uuid4().hex)
            try:
                repo.seed(date(2030, 1, 2))
                graph = create_graph(repo, extractor("offline"))
                good = demo_cases()[-1][0].model_dump()
                for label, run_id in ids.items():
                    sample = (
                        good
                        if label == "success"
                        else {**good, "visit_id": "UNKNOWN", "event_id": "invalid-visit"}
                    )
                    with tracing_context(enabled=True, project_name=project, client=client):
                        try:
                            result = graph.invoke(
                                {"call": sample},
                                {
                                    "run_id": run_id,
                                    "run_name": f"RepairDesk v2 {label}",
                                    "tags": ["synthetic", "offline-extractor"],
                                },
                            )
                        except ValueError as exc:
                            if label != "failed" or "Unknown visit" not in str(exc):
                                raise
                        else:
                            if label != "success" or result["result"]["action"] != "confirmed":
                                raise RuntimeError("Unexpected trace scenario result")
            finally:
                repo.close()  # before Windows attempts to unlink the SQLite file
        wait_for_all_tracers()
        client.flush()
        urls = {}
        for label, run_id in ids.items():
            for attempt in range(6):
                try:
                    urls[label] = share_verified(client, project, run_id, label == "failed")
                    break
                except (ValueError, TypeError):
                    raise
                except Exception:
                    if attempt == 5:
                        raise
                    time.sleep(min(2**attempt, 8))
        return urls
    finally:
        client.close()
