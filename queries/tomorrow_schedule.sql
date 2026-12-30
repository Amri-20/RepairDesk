-- psql: set run_id and service_date before running. Holds are NOT dispatchable.
SELECT r.service_date, t.name AS technician, s.slot, v.visit_id, v.status
FROM rd_schedule AS s
JOIN rd_runs AS r ON r.run_id = s.run_id
JOIN rd_technicians AS t ON t.run_id = s.run_id AND t.tech_id = s.tech_id
JOIN rd_visits AS v ON v.run_id = s.run_id AND v.visit_id = s.visit_id
JOIN rd_customers AS c ON c.run_id = v.run_id AND c.customer_id = v.customer_id
WHERE s.run_id = :'run_id' AND r.service_date = :'service_date'::date
  AND NOT c.do_not_call AND v.status IN ('confirmed','rescheduled','waitlist_confirmed')
ORDER BY t.tech_id,s.slot;
