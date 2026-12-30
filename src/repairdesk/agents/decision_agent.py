"""Only this node may change schedule state."""

from ..domain import Call, Details, State


def decision_agent(repo):
    def run(state: State):
        action = state["disposition"]
        facts = state.get("detail")
        if facts is None and action in {"urgent", "opt_out"}:
            facts = Details(
                problem=None,
                landmark=None,
                preferred_slot=None,
                availability="unclear",
                urgent=action == "urgent",
                opt_out=action == "opt_out",
                question=None,
            ).model_dump()
        result = repo.apply(
            Call.model_validate(state["call"]),
            action,
            facts,
            state.get("faq"),
            state["conversation"],
            state["route"] + ["decision"],
        )
        return {"result": result, "route": result["route"]}

    return run


def human_handoff(state: State):
    # The durable handoff is already queued transactionally; no real page or call.
    return {"result": state["result"]}
