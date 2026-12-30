"""Rebuild local callback-tree evidence without sending anything to a hosted service."""

import json
from contextlib import closing
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

from langchain_core.tracers.run_collector import RunCollectorCallbackHandler
from langsmith import tracing_context

from repairdesk.fixtures import demo_cases
from repairdesk.language import extractor
from repairdesk.persistence.repository import BookingRepository
from repairdesk.workflow import create_graph


def summarize(run):
    return {
        "id": str(run.id),
        "name": run.name,
        "type": run.run_type,
        "start_time": run.start_time.isoformat(),
        "end_time": run.end_time.isoformat() if run.end_time else None,
        "error": bool(run.error),
        "children": [summarize(child) for child in run.child_runs],
    }


def main():
    out = Path("evidence/local-traces")
    out.mkdir(parents=True, exist_ok=True)
    with (
        TemporaryDirectory() as tmp,
        closing(BookingRepository.local(Path(tmp) / "trace.sqlite", "local-reference")) as repo,
    ):
        repo.seed(date(2030, 1, 2))
        graph = create_graph(repo, extractor("offline"))
        good = demo_cases()[-1][0].model_dump()
        for label, payload in [
            ("success", good),
            ("failed", {**good, "visit_id": "UNKNOWN", "event_id": "bad-visit"}),
        ]:
            collector = RunCollectorCallbackHandler()
            with tracing_context(enabled=False):
                try:
                    graph.invoke(
                        {"call": payload},
                        config={"run_name": f"RepairDesk v2 {label}", "callbacks": [collector]},
                    )
                except ValueError as exc:
                    if label != "failed" or "Unknown visit" not in str(exc):
                        raise
            root = collector.traced_runs[0]
            summary = summarize(root)
            if summary["error"] != (label == "failed"):
                raise ValueError("Unexpected local trace status")
            (out / f"{label}.json").write_text(
                json.dumps(
                    {"mode": "local callback evidence; not a hosted share URL", "root": summary},
                    indent=2,
                )
                + "\n",
                encoding="utf-8",
            )


if __name__ == "__main__":
    main()
