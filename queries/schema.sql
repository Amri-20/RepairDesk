-- PostgreSQL DDL derived from the SQLAlchemy tables used at run time.
CREATE TABLE rd_runs (
	run_id VARCHAR NOT NULL,
	service_date DATE NOT NULL,
	PRIMARY KEY (run_id)
);

CREATE TABLE rd_customers (
	run_id VARCHAR NOT NULL,
	customer_id VARCHAR NOT NULL,
	do_not_call BOOLEAN NOT NULL,
	PRIMARY KEY (run_id, customer_id),
	FOREIGN KEY(run_id) REFERENCES rd_runs (run_id)
);

CREATE TABLE rd_technicians (
	run_id VARCHAR NOT NULL,
	tech_id VARCHAR NOT NULL,
	name VARCHAR NOT NULL,
	skill VARCHAR NOT NULL,
	PRIMARY KEY (run_id, tech_id),
	FOREIGN KEY(run_id) REFERENCES rd_runs (run_id)
);

CREATE TABLE rd_visits (
	run_id VARCHAR NOT NULL,
	visit_id VARCHAR NOT NULL,
	customer_id VARCHAR NOT NULL,
	tech_id VARCHAR NOT NULL,
	status VARCHAR NOT NULL,
	PRIMARY KEY (run_id, visit_id),
	FOREIGN KEY(run_id, customer_id) REFERENCES rd_customers (run_id, customer_id),
	FOREIGN KEY(run_id, tech_id) REFERENCES rd_technicians (run_id, tech_id)
);

CREATE TABLE rd_waitlist (
	run_id VARCHAR NOT NULL,
	priority INTEGER NOT NULL,
	customer_id VARCHAR NOT NULL,
	skill VARCHAR NOT NULL,
	preferred_slot VARCHAR NOT NULL,
	preconfirmed BOOLEAN NOT NULL,
	assigned BOOLEAN NOT NULL,
	PRIMARY KEY (run_id, priority),
	UNIQUE (run_id, customer_id),
	FOREIGN KEY(run_id, customer_id) REFERENCES rd_customers (run_id, customer_id)
);

CREATE TABLE rd_call_responses (
	run_id VARCHAR NOT NULL,
	event_id VARCHAR NOT NULL,
	visit_id VARCHAR NOT NULL,
	key VARCHAR,
	decision VARCHAR NOT NULL,
	reason TEXT NOT NULL,
	PRIMARY KEY (run_id, event_id),
	FOREIGN KEY(run_id, visit_id) REFERENCES rd_visits (run_id, visit_id)
);

CREATE TABLE rd_schedule (
	run_id VARCHAR NOT NULL,
	tech_id VARCHAR NOT NULL,
	slot VARCHAR NOT NULL,
	visit_id VARCHAR NOT NULL,
	PRIMARY KEY (run_id, tech_id, slot),
	UNIQUE (run_id, visit_id),
	CHECK (slot IN ('09:00','11:00','14:00','16:00')),
	FOREIGN KEY(run_id, visit_id) REFERENCES rd_visits (run_id, visit_id),
	FOREIGN KEY(run_id, tech_id) REFERENCES rd_technicians (run_id, tech_id)
);

CREATE TABLE rd_audit_outbox (
	run_id VARCHAR NOT NULL,
	event_id VARCHAR NOT NULL,
	payload TEXT NOT NULL,
	delivered BOOLEAN NOT NULL,
	PRIMARY KEY (run_id, event_id),
	FOREIGN KEY(run_id, event_id) REFERENCES rd_call_responses (run_id, event_id)
);
