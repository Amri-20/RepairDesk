from datetime import date

import pytest

from repairdesk.language import extractor
from repairdesk.persistence.repository import BookingRepository
from repairdesk.workflow import create_graph


@pytest.fixture
def repo(tmp_path):
    r = BookingRepository.local(tmp_path / "data.sqlite", "test-day")
    r.seed(date(2026, 12, 31))
    try:
        yield r
    finally:
        r.close()


@pytest.fixture
def dispatch(repo):
    g = create_graph(repo, extractor("offline"))
    return lambda call: g.invoke({"call": call.model_dump()})["result"]
