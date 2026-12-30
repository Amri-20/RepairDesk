import json
from pathlib import Path

import pytest

from repairdesk.domain import Details
from repairdesk.knowledge import retrieve
from repairdesk.language import exact_slot, rule_extract


@pytest.mark.parametrize(
    "s",
    ["23 am", "14:00 or 15:00", "09:00 or 11:00", "maybe 11:00", "after lunch", "09:30", "at 13pm"],
)
def test_abstains_on_bad_times(s):
    assert exact_slot(s) is None


@pytest.mark.parametrize(
    ("s", "slot"), [("9 am", "09:00"), ("11:00", "11:00"), ("2 pm", "14:00"), ("16:00 बजे", "16:00")]
)
def test_explicit_times(s, slot):
    assert exact_slot(s) == slot


@pytest.mark.parametrize("s", ["not available at 11:00", "11:00 बजे नहीं आ सकता", "I won’t be home"])
def test_absence(s):
    assert rule_extract(s).availability == "absent"


@pytest.mark.parametrize(
    "s",
    [
        "How much will the repair cost?",
        "What is the inspection fee and what is the total repair cost?",
        "What is the warranty?",
    ],
)
def test_unknown_and_compound_question(s):
    assert retrieve(s)["source"] is None


def test_training_data():
    items = [
        json.loads(line)
        for line in (Path(__file__).resolve().parents[1] / "data/training.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
    ]
    assert len(items) == 10 and {i["language"] for i in items} == {"hi", "en"}
    for i in items:
        assert Details.model_validate(i["output"]) == rule_extract(i["input"])
