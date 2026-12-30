import pytest
from langchain_core.runnables import RunnableLambda

from repairdesk.domain import Call
from repairdesk.fixtures import demo_cases
from repairdesk.workflow import create_graph


@pytest.mark.parametrize(("event", "decision"), demo_cases(), ids=[x[1] for x in demo_cases()])
def test_fixtures(repo, dispatch, event, decision):
    d = dispatch(event)
    assert d["action"] == decision
    assert d["reason"] and d["input"] == event.model_dump()
    assert repo.documents() == [d]
    if d["human_handoff"]:
        assert d["route"][-1] == "human_handoff"
        assert not repo.schedule()


def test_backfill_and_replay(repo, dispatch):
    call = demo_cases()[8][0]
    result = dispatch(call)
    assert result["backfill"]["customer_id"] == "C11"
    assert dispatch(call) == result
    assert len(repo.documents()) == 1
    assert {x["visit_id"] for x in repo.schedule()} == {"W01"}
    with pytest.raises(ValueError, match="different payload"):
        dispatch(call.model_copy(update={"reply": "different"}))


def test_opt_out_blocks_future_interaction(repo, dispatch):
    e = demo_cases()[7][0]
    dispatch(e)
    later = dispatch(
        e.model_copy(update={"event_id": "retry", "reply": "Fridge leaks; near gate; 11:00"})
    )
    assert later["action"] == "suppressed" and later["transcript"] == []
    assert repo.schedule() == []


def test_move_target_and_backfill(repo, dispatch):
    e = Call(visit_id="V09", event_id="move", key="3", reply="AC noisy; near Gate; 14:00")
    d = dispatch(e)
    assert d["action"] == "rescheduled" and d["backfill"]["customer_id"] == "C13"
    assert {(x["visit_id"], x["slot"]) for x in repo.schedule()} == {
        ("V09", "14:00"),
        ("W03", "09:00"),
    }


def test_unchanged_reschedule(repo, dispatch):
    e = Call(visit_id="V09", event_id="same", key="3", reply="AC noisy; near Gate; 09:00")
    assert dispatch(e)["action"] == "unclear"


def test_malformed_model_result_goes_to_staff(repo):
    graph = create_graph(repo, RunnableLambda(lambda x: {"not_the_schema": True}))
    e = Call(
        visit_id="V01", event_id="bad-provider", key="1", reply="Washer leaks; near Gate; 09:00"
    )
    out = graph.invoke({"call": e.model_dump()})["result"]
    assert out["action"] == "extractor_error" and out["human_handoff"]
    assert not repo.schedule()


def test_known_question_returns_bounded_passage(dispatch):
    e = Call(
        visit_id="V01",
        event_id="known",
        key="1",
        reply="Washer leaks; near Gate; 09:00; What is the inspection fee?",
    )
    d = dispatch(e)
    assert d["action"] == "confirmed" and d["faq"]["source"] == "price.inspection"


def test_unknown_visit_is_real_failure(repo, dispatch):
    with pytest.raises(ValueError, match="Unknown visit"):
        dispatch(Call(visit_id="UNKNOWN", event_id="nope", key="1"))
    assert not repo.documents()
