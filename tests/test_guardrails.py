"""Regressions found in review, independent of a model's confidence."""

import pytest
from langchain_core.runnables import RunnableLambda

from repairdesk.domain import Call
from repairdesk.knowledge import retrieve
from repairdesk.language import exact_slot, rule_extract
from repairdesk.workflow import create_graph


@pytest.mark.parametrize(
    "text", ["I won't be available at 11:00", "I will not be available tomorrow"]
)
def test_negative_availability(text):
    assert rule_extract(text).availability == "absent"


def test_unqualified_alternative():
    assert exact_slot("11:00 or 2") is None


@pytest.mark.parametrize(
    "question", ["What is the inspection charge?", "How much is an inspection?"]
)
def test_grounded_paraphrases(question):
    assert retrieve(question)["source"] == "price.inspection"


def test_invented_model_details_never_confirm(repo):
    fake = rule_extract("AC noisy; near Main Gate; 11:00")
    g = create_graph(repo, RunnableLambda(lambda _: fake))
    call = Call(visit_id="V02", event_id="fabrication-test", key="1", reply="11:00")
    assert g.invoke({"call": call.model_dump()})["result"]["action"] == "unclear"
    assert not repo.schedule()


@pytest.mark.parametrize("wrong_question", ["What is the inspection fee?", None])
def test_raw_unknown_price_overrides_invented_or_dropped_question(repo, wrong_question):
    text = "AC noisy; near Main Gate; 11:00; How much will the repair cost?"
    fake = rule_extract(text).model_copy(update={"question": wrong_question})
    g = create_graph(repo, RunnableLambda(lambda _: fake))
    call = Call(visit_id="V02", event_id="q-grounding", key="1", reply=text)
    result = g.invoke({"call": call.model_dump()})["result"]
    assert result["action"] == "unknown_answer"
    assert result["faq"]["source"] is None
    assert result["details"]["question"] == "How much will the repair cost?"
    assert not repo.schedule()
