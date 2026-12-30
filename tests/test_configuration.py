from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from repairdesk.observability import share_verified
from repairdesk.settings import Settings


def test_env_loaded_without_clobber(tmp_path, monkeypatch):
    env_file = tmp_path / ".env"
    env_file.write_text("REPAIRDESK_MODE=live\nREPAIRDESK_MODEL=from-file\n", encoding="utf-8")
    monkeypatch.setenv("REPAIRDESK_MODE", "offline")
    monkeypatch.delenv("REPAIRDESK_MODEL", raising=False)
    cfg = Settings.from_environment(env_file)
    assert cfg.mode == "offline" and cfg.model == "from-file"


def test_share_supplies_both_ids():
    client = Mock()
    client.read_run.return_value = SimpleNamespace(
        error=None, session_id="project-id", trace_id="trace-id"
    )
    client.share_run.return_value = "example-public-link"
    assert share_verified(client, "project", "run-id", False) == "example-public-link"
    client.share_run.assert_called_once_with("run-id", session_id="project-id", trace_id="trace-id")


def test_failed_trace_checks_status():
    client = Mock()
    client.read_run.return_value = SimpleNamespace(error=None, session_id="a", trace_id="b")
    with pytest.raises(ValueError):
        share_verified(client, "project", "run-id", True)
    client.share_run.assert_not_called()
