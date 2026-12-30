"""One transaction changes a reservation, promotes an eligible waiter, and records the outcome."""

import json
from contextlib import contextmanager
from datetime import date
from pathlib import Path

from sqlalchemy import create_engine, event, select, text
from sqlalchemy.engine import URL

from ..domain import HUMAN, REASONS, Call
from ..fixtures import TECHS, VISITS, WAIT
from . import schema as S


class BookingRepository:
    def __init__(self, url, run_id: str):
        self.engine = create_engine(url, hide_parameters=True)
        self.run_id = run_id
        if self.engine.dialect.name == "sqlite":

            @event.listens_for(self.engine, "connect")
            def pragmas(conn, _record):
                conn.execute("PRAGMA foreign_keys=ON")
                conn.execute("PRAGMA busy_timeout=15000")

    @classmethod
    def local(cls, file: Path, run_id: str):
        # SQLAlchemy URL.create handles drive letters and backslashes on Windows.
        return cls(URL.create("sqlite", database=str(file.resolve())), run_id)

    def close(self):
        self.engine.dispose()

    def seed(self, day: date):
        r = self.run_id
        S.metadata.create_all(self.engine)
        with self.engine.begin() as c:
            c.execute(S.runs.insert().values(run_id=r, service_date=day))
            c.execute(
                S.customers.insert(),
                [dict(run_id=r, customer_id=f"C{i:02d}", do_not_call=False) for i in range(1, 15)],
            )
            c.execute(
                S.techs.insert(), [dict(run_id=r, tech_id=t, name=n, skill=s) for t, n, s in TECHS]
            )
            c.execute(
                S.visits.insert(),
                [
                    dict(run_id=r, visit_id=v, customer_id=k, tech_id=t, status="reserved")
                    for v, k, t, h in VISITS
                ],
            )
            c.execute(
                S.schedule.insert(),
                [dict(run_id=r, tech_id=t, slot=h, visit_id=v) for v, k, t, h in VISITS],
            )
            c.execute(
                S.waiting.insert(),
                [
                    dict(
                        run_id=r,
                        priority=p,
                        customer_id=k,
                        skill=s,
                        preferred_slot=h,
                        preconfirmed=True,
                        assigned=False,
                    )
                    for p, k, s, h in WAIT
                ],
            )

    @contextmanager
    def _transaction(self):
        with self.engine.begin() as c:
            if self.engine.dialect.name == "sqlite":
                c.exec_driver_sql("BEGIN IMMEDIATE")
            else:
                c.execute(
                    select(S.runs.c.run_id).where(S.runs.c.run_id == self.run_id).with_for_update()
                ).scalar_one()
            yield c

    def _audit(self, c, call: Call):
        row = c.execute(
            select(S.outbox.c.payload).where(
                S.outbox.c.run_id == self.run_id, S.outbox.c.event_id == call.event_id
            )
        ).scalar_one_or_none()
        if row is None:
            return None
        doc = json.loads(row)
        if doc["input"] != call.model_dump():
            raise ValueError("Event ID already used for a different payload")
        return doc

    def _context(self, c, visit_id):
        row = (
            c.execute(
                text("""SELECT v.visit_id,v.customer_id,v.tech_id,v.status,k.do_not_call,t.skill,s.slot
            FROM rd_visits v JOIN rd_customers k ON (v.run_id=k.run_id AND v.customer_id=k.customer_id)
            JOIN rd_technicians t ON (v.run_id=t.run_id AND v.tech_id=t.tech_id)
            LEFT JOIN rd_schedule s ON (v.run_id=s.run_id AND v.visit_id=s.visit_id)
            WHERE v.run_id=:r AND v.visit_id=:v"""),
                {"r": self.run_id, "v": visit_id},
            )
            .mappings()
            .first()
        )
        if row is None:
            raise ValueError("Unknown visit")
        return dict(row)

    def prepare(self, call: Call):
        with self.engine.connect() as c:
            return self._audit(c, call), self._context(c, call.visit_id)

    def _backfill(self, c, ctx):
        w = (
            c.execute(
                text("""SELECT w.* FROM rd_waitlist w JOIN rd_customers k
            ON (w.run_id=k.run_id AND w.customer_id=k.customer_id)
            WHERE w.run_id=:r AND w.skill=:skill AND w.preferred_slot=:slot AND w.preconfirmed
            AND NOT w.assigned AND NOT k.do_not_call ORDER BY w.priority LIMIT 1"""),
                {"r": self.run_id, "skill": ctx["skill"], "slot": ctx["slot"]},
            )
            .mappings()
            .first()
        )
        if not w:
            return None
        v = f"W{w['priority']:02d}"
        c.execute(
            S.visits.insert().values(
                run_id=self.run_id,
                visit_id=v,
                customer_id=w["customer_id"],
                tech_id=ctx["tech_id"],
                status="waitlist_confirmed",
            )
        )
        c.execute(
            S.schedule.insert().values(
                run_id=self.run_id, visit_id=v, tech_id=ctx["tech_id"], slot=ctx["slot"]
            )
        )
        c.execute(
            S.waiting.update()
            .where(S.waiting.c.run_id == self.run_id, S.waiting.c.priority == w["priority"])
            .values(assigned=True)
        )
        return {
            "visit_id": v,
            "customer_id": w["customer_id"],
            "tech_id": ctx["tech_id"],
            "slot": ctx["slot"],
            "reason": "First eligible preconfirmed waiting customer with matching skill and slot.",
        }

    def apply(
        self,
        call: Call,
        action: str,
        detail: dict | None,
        faq: dict | None,
        chat: list,
        route: list,
    ):
        r = self.run_id
        with self._transaction() as c:
            cached = self._audit(c, call)
            if cached is not None:
                return cached
            ctx = self._context(c, call.visit_id)
            refill = None
            at_visit = (S.schedule.c.run_id == r) & (S.schedule.c.visit_id == call.visit_id)
            if ctx["do_not_call"]:
                action = "suppressed"
                chat = []
            elif action == "opt_out":
                c.execute(
                    S.customers.update()
                    .where(
                        S.customers.c.run_id == r, S.customers.c.customer_id == ctx["customer_id"]
                    )
                    .values(do_not_call=True)
                )
            elif ctx["slot"] is None:
                action = "closed"
            elif action == "cancelled":
                c.execute(S.schedule.delete().where(at_visit))
                refill = self._backfill(c, ctx)
            elif action == "confirmed":
                dest = detail["preferred_slot"]
                if call.key == "3" and dest == ctx["slot"]:
                    action = "unclear"
                elif dest != ctx["slot"]:
                    busy = c.execute(
                        select(S.schedule.c.visit_id).where(
                            S.schedule.c.run_id == r,
                            S.schedule.c.tech_id == ctx["tech_id"],
                            S.schedule.c.slot == dest,
                        )
                    ).scalar_one_or_none()
                    if busy:
                        action = "slot_full"
                    else:
                        c.execute(S.schedule.update().where(at_visit).values(slot=dest))
                        action = "rescheduled"
                        refill = self._backfill(c, ctx)
            human = action in HUMAN
            if action not in {"closed", "suppressed"}:
                c.execute(
                    S.visits.update()
                    .where(S.visits.c.run_id == r, S.visits.c.visit_id == call.visit_id)
                    .values(status="hold" if human else action)
                )
            reason = REASONS[action]
            if action not in {"no_answer", "suppressed"}:
                chat = chat + [{"speaker": "agent", "text": reason}]
            doc = {
                "run_id": r,
                "event_id": call.event_id,
                "visit_id": call.visit_id,
                "input": call.model_dump(),
                "action": action,
                "reason": reason,
                "human_handoff": human,
                "details": detail,
                "faq": faq,
                "transcript": chat,
                "backfill": refill,
                "route": route + (["human_handoff"] if human else []),
            }
            c.execute(
                S.responses.insert().values(
                    run_id=r,
                    event_id=call.event_id,
                    visit_id=call.visit_id,
                    key=call.key,
                    decision=action,
                    reason=reason,
                )
            )
            c.execute(
                S.outbox.insert().values(
                    run_id=r,
                    event_id=call.event_id,
                    payload=json.dumps(doc, ensure_ascii=False),
                    delivered=False,
                )
            )
            return doc

    def schedule(self, ledger=False):
        query = """SELECT r.service_date,t.tech_id,t.name,s.slot,s.visit_id,v.status
        FROM rd_schedule s JOIN rd_runs r ON (r.run_id=s.run_id)
        JOIN rd_visits v ON (v.run_id=s.run_id AND v.visit_id=s.visit_id)
        JOIN rd_technicians t ON (t.run_id=s.run_id AND t.tech_id=s.tech_id)
        JOIN rd_customers k ON (k.run_id=v.run_id AND k.customer_id=v.customer_id)
        WHERE r.run_id=:r"""
        if not ledger:
            query += " AND NOT k.do_not_call AND v.status IN ('confirmed','rescheduled','waitlist_confirmed')"
        with self.engine.connect() as c:
            return [
                dict(x)
                for x in c.execute(
                    text(query + " ORDER BY t.tech_id,s.slot"), {"r": self.run_id}
                ).mappings()
            ]

    def documents(self, pending_only=False):
        stmt = (
            select(S.outbox.c.payload)
            .where(S.outbox.c.run_id == self.run_id)
            .order_by(S.outbox.c.event_id)
        )
        if pending_only:
            stmt = stmt.where(S.outbox.c.delivered.is_(False))
        with self.engine.connect() as c:
            return [json.loads(v) for v in c.execute(stmt).scalars()]

    def mark_delivered(self, event_id):
        with self.engine.begin() as c:
            c.execute(
                S.outbox.update()
                .where(S.outbox.c.run_id == self.run_id, S.outbox.c.event_id == event_id)
                .values(delivered=True)
            )
