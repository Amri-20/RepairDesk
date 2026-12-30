"""Stable reviewer entry point: python -m repairdesk demo --out runs/first."""

import argparse
import json
import sys
import uuid
from contextlib import closing
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from langsmith import tracing_context

from .domain import Call
from .fixtures import demo_cases
from .knowledge import retrieve
from .language import extractor
from .observability import publish_synthetic
from .persistence.mongo import deliver
from .persistence.repository import BookingRepository
from .settings import Settings
from .workflow import create_graph


def write_json(path, obj):
    path.write_text(
        json.dumps(obj, indent=2, ensure_ascii=False, default=str) + "\n", encoding="utf-8"
    )


def tomorrow():
    return datetime.now(timezone(timedelta(hours=5, minutes=30))).date() + timedelta(days=1)


def repository(cfg, folder, run_id, backend):
    if backend == "postgresql":
        if not cfg.database_url:
            raise ValueError("Set the same database URLs used when creating this run")
        return BookingRepository(cfg.database_url, run_id)
    return BookingRepository.local(folder / "bookings.sqlite", run_id)


def show_schedule(rows):
    print("Technician  Start  Visit  Status")
    for row in rows:
        print(f"{row['tech_id']:10} {row['slot']:5}  {row['visit_id']:5}  {row['status']}")


def export(repo, folder, cfg):
    write_json(folder / "dispatch.json", repo.schedule())
    write_json(folder / "reservations.json", repo.schedule(ledger=True))
    write_json(folder / "decisions.json", repo.documents())
    if cfg.mongo_uri:
        write_json(folder / "mongo-handoffs.json", deliver(repo, cfg.mongo_uri))


def parser():
    p = argparse.ArgumentParser(
        prog="repairdesk", description="Mock repair visit confirmation and dispatch"
    )
    cmd = p.add_subparsers(dest="command", required=True)
    for name in ("demo", "init", "schedule", "call", "sync"):
        sub = cmd.add_parser(name)
        sub.add_argument(
            "--out",
            type=Path,
            required=True,
            help="Run directory; use an empty directory for demo/init",
        )
        if name in {"demo", "init"}:
            sub.add_argument(
                "--date",
                type=date.fromisoformat,
                help="ISO service date; defaults to tomorrow in IST",
            )
        if name == "schedule":
            sub.add_argument(
                "--ledger", action="store_true", help="Include non-dispatchable reservations"
            )
        if name == "call":
            sub.add_argument("--visit", required=True)
            sub.add_argument("--key", help="Omit to simulate no answer")
            sub.add_argument("--reply", default="")
            sub.add_argument("--event-id", default=None)
    cmd.add_parser("faq").add_argument("question")
    cmd.add_parser("trace").add_argument(
        "--share-synthetic",
        action="store_true",
        required=True,
        help="Upload and share two synthetic LangSmith traces",
    )
    return p


def execute(args, cfg):
    cmd = args.command
    if cmd == "faq":
        print(json.dumps(retrieve(args.question), ensure_ascii=False, indent=2))
        return 0
    if cmd == "trace":
        for label, url in publish_synthetic().items():
            print(f"{label}: {url}")
        return 0
    out = args.out
    if cmd in {"demo", "init"}:
        if out.exists() and (not out.is_dir() or any(out.iterdir())):
            raise ValueError(
                "Choose a new or empty --out folder; existing evidence was not changed"
            )
        out.mkdir(exist_ok=True, parents=True)
        day = args.date or tomorrow()
        info = {
            "run_id": uuid.uuid4().hex,
            "service_date": day.isoformat(),
            "backend": "postgresql" if cfg.database_url else "sqlite",
            "extractor": cfg.mode,
        }
        with closing(repository(cfg, out, info["run_id"], info["backend"])) as repo:
            repo.seed(day)
            write_json(out / "run.json", info)
            if cmd == "init":
                print("Seeded: 10 reservations, 3 technicians, 4 preconfirmed waiting customers.")
                return 0
            graph = create_graph(repo, extractor(cfg.mode, cfg.model))
            checks = []
            for i, (call, expected) in enumerate(demo_cases(), 1):
                with tracing_context(enabled=False):
                    doc = graph.invoke({"call": call.model_dump()})["result"]
                print(f"{call.visit_id}  {doc['action']:16} {doc['reason']}")
                if doc["backfill"]:
                    print("  Waitlist:", doc["backfill"])
                if i <= 8:
                    checks.append(
                        {
                            "case": i,
                            "input": call.model_dump(),
                            "expected": expected,
                            "observed": doc["action"],
                            "pass": expected == doc["action"],
                        }
                    )
            write_json(out / "eight-cases.json", checks)
            export(repo, out, cfg)
            show_schedule(repo.schedule())
            passed = sum(x["pass"] for x in checks)
            print(f"{passed}/8 required outcomes matched. Evidence: {out}")
            return int(passed != 8)
    info = json.loads((out / "run.json").read_text(encoding="utf-8"))
    with closing(repository(cfg, out, info["run_id"], info["backend"])) as repo:
        if cmd == "schedule":
            show_schedule(repo.schedule(args.ledger))
        elif cmd == "call":
            call = Call(
                visit_id=args.visit,
                key=args.key,
                reply=args.reply,
                event_id=args.event_id or uuid.uuid4().hex,
            )
            with tracing_context(enabled=False):
                result = create_graph(repo, extractor(cfg.mode, cfg.model)).invoke(
                    {"call": call.model_dump()}
                )["result"]
            print(json.dumps(result, ensure_ascii=False, indent=2))
            export(repo, out, cfg)
        else:
            if not cfg.mongo_uri:
                raise ValueError("Set REPAIRDESK_MONGO_URI to synchronize the outbox")
            write_json(out / "mongo-handoffs.json", deliver(repo, cfg.mongo_uri))
    return 0


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        return execute(args, Settings.from_environment())
    except (ValueError, FileNotFoundError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
