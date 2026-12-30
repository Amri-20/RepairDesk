# A 20-minute walkthrough

**0–3 minutes: show the result.** Run the 10-call demo and compare dispatch with the full reservation ledger. Two customers are ready for a technician, eight original visits need human attention. A held slot is occupied, not dispatchable.

**3–7: trace one decision.** Walk V06 (Hindi) through `agents/calling_agent.py`, `detail_agent.py`, `decision_agent.py` and `workflow.py`. Show the exact typed JSON in `decisions.json`. The model describes a message. Only the decision node can commit. Discuss why source-grounding checks, time ambiguity and safe abstention matter.

**7–11: explain correctness.** Follow V04 cancellation in `persistence/repository.py`. It frees T1 at 16:00 and fills from the earliest skill/time-compatible waiter who has already consented. Show the SQL primary key on (run, technician, slot), unique (run, visit), transaction and per-run row lock. Show the two-writer integration test. Explain the distinction between one isolated simulation and a continuously running production scheduler.

**11–14: explain failure handling.** A valid opt-out is not cancellation; an unknown price is not a quote; a correctly handled safety escalation is not a crashed graph. Replaying the same event reuses the stored decision. A different payload with that ID is rejected. A Mongo outage leaves SQL intact. Demonstrate pending outbox recovery with `sync`.

**14–17: explain model and retrieval.** One path uses LangChain with a real configurable chat API; the default offline path uses an explicitly named reference parser. Discuss what was tested and what has not been measured on a hosted model. The local retriever uses normalized tokens, inverse-frequency weighting, conservative confidence thresholds and extractive answers. It is not a neural vector search. A new unknown domain or combined question intentionally abstains.

**17–20: show integration and traces.** Point to the design PDF, dispatch SQL and Mongo handoff query. In LangSmith show the successful confirmation and the failed unknown-visit root. The separately published synthetic links must come from this v2 graph. Never expose a secret key or customer data. A live telephone connector and staff-resolution service are proposed interfaces, not implemented claims.
