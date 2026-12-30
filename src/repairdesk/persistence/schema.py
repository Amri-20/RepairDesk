"""Portable relational schema; PostgreSQL is the required deployment backend."""

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    Date,
    ForeignKey,
    ForeignKeyConstraint,
    Integer,
    MetaData,
    String,
    Table,
    Text,
    UniqueConstraint,
)

metadata = MetaData()
runs = Table(
    "rd_runs",
    metadata,
    Column("run_id", String, primary_key=True),
    Column("service_date", Date, nullable=False),
)
customers = Table(
    "rd_customers",
    metadata,
    Column("run_id", String, ForeignKey("rd_runs.run_id"), primary_key=True),
    Column("customer_id", String, primary_key=True),
    Column("do_not_call", Boolean, nullable=False),
)
techs = Table(
    "rd_technicians",
    metadata,
    Column("run_id", String, ForeignKey("rd_runs.run_id"), primary_key=True),
    Column("tech_id", String, primary_key=True),
    Column("name", String, nullable=False),
    Column("skill", String, nullable=False),
)
visits = Table(
    "rd_visits",
    metadata,
    Column("run_id", String, primary_key=True),
    Column("visit_id", String, primary_key=True),
    Column("customer_id", String, nullable=False),
    Column("tech_id", String, nullable=False),
    Column("status", String, nullable=False),
    ForeignKeyConstraint(
        ["run_id", "customer_id"], ["rd_customers.run_id", "rd_customers.customer_id"]
    ),
    ForeignKeyConstraint(
        ["run_id", "tech_id"], ["rd_technicians.run_id", "rd_technicians.tech_id"]
    ),
)
schedule = Table(
    "rd_schedule",
    metadata,
    Column("run_id", String, primary_key=True),
    Column("tech_id", String, primary_key=True),
    Column("slot", String, primary_key=True),
    Column("visit_id", String, nullable=False),
    UniqueConstraint("run_id", "visit_id"),
    CheckConstraint("slot IN ('09:00','11:00','14:00','16:00')"),
    ForeignKeyConstraint(["run_id", "visit_id"], ["rd_visits.run_id", "rd_visits.visit_id"]),
    ForeignKeyConstraint(
        ["run_id", "tech_id"], ["rd_technicians.run_id", "rd_technicians.tech_id"]
    ),
)
waiting = Table(
    "rd_waitlist",
    metadata,
    Column("run_id", String, primary_key=True),
    Column("priority", Integer, primary_key=True),
    Column("customer_id", String, nullable=False),
    Column("skill", String, nullable=False),
    Column("preferred_slot", String, nullable=False),
    Column("preconfirmed", Boolean, nullable=False),
    Column("assigned", Boolean, nullable=False),
    UniqueConstraint("run_id", "customer_id"),
    ForeignKeyConstraint(
        ["run_id", "customer_id"], ["rd_customers.run_id", "rd_customers.customer_id"]
    ),
)
responses = Table(
    "rd_call_responses",
    metadata,
    Column("run_id", String, primary_key=True),
    Column("event_id", String, primary_key=True),
    Column("visit_id", String, nullable=False),
    Column("key", String),
    Column("decision", String, nullable=False),
    Column("reason", Text, nullable=False),
    ForeignKeyConstraint(["run_id", "visit_id"], ["rd_visits.run_id", "rd_visits.visit_id"]),
)
outbox = Table(
    "rd_audit_outbox",
    metadata,
    Column("run_id", String, primary_key=True),
    Column("event_id", String, primary_key=True),
    Column("payload", Text, nullable=False),
    Column("delivered", Boolean, nullable=False),
    ForeignKeyConstraint(
        ["run_id", "event_id"], ["rd_call_responses.run_id", "rd_call_responses.event_id"]
    ),
)
