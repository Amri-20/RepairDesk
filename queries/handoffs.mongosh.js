// Set RUN_ID to the value printed in your run.json before running in mongosh.
db.getSiblingDB("repairdesk_v2").calls.find(
  {run_id: RUN_ID, human_handoff: true},
  {_id:0, event_id:1, visit_id:1, action:1, reason:1}
).sort({event_id:1})
