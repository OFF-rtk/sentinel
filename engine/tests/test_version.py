"""The engine reports one version number everywhere (FR-011, mismatch D-7)."""

import asyncio
import re
from types import SimpleNamespace

import pytest

import main
from conftest import REPO
from core.models.navigator import NavigatorPolicyEngine
from core.version import ENGINE_VERSION
from persistence.audit_logger import AuditLogger

ENGINE = REPO / "engine"


def audit_record():
    """A record as the engine builds it, without a database."""
    logger = AuditLogger.__new__(AuditLogger)
    logger.geoip = None
    request = SimpleNamespace(ip_address="127.0.0.1", user_agent="test", user_id="test")
    action = SimpleNamespace(service="test", action_type="test", resource_target="test", transaction_details={})
    payload = SimpleNamespace(eval_id=None, session_start_time=0, request_context=request, client_fingerprint=None,
                              role="test", session_id="test", business_context=action, mfa_status="verified")
    return logger._build_entry(payload, SimpleNamespace(decision="ALLOW", risk=0.0))


def test_health_and_the_api_description():
    assert asyncio.run(main.health_check())["version"] == ENGINE_VERSION
    assert main.app.version == ENGINE_VERSION


def test_the_audit_record():
    """With a "v" in front, as in version 2.1: the format of the audit record is frozen (D-008)."""
    assert audit_record()["sentinel_analysis"]["engine_version"] == f"v{ENGINE_VERSION}" == "v2.1.0"


def test_the_navigator():
    assert NavigatorPolicyEngine().evaluate({}).engine_version == ENGINE_VERSION


def test_the_orchestrator_names_no_version_of_its_own():
    text = (ENGINE / "core" / "orchestrator.py").read_text()
    assert not re.findall(r"\bv\d+\.\d+\b", text)


@pytest.mark.parametrize("doc, line", [
    ("docs/api.md", r"\*\*Version\*\*: (\S+)"),
    ("docs/roadmap.md", r"currently in \*\*v([\d.]+)\*\*"),
    ("docs/sentinel_middleware.md", r'"version": "([\d.]+)"'),
])
def test_the_docs(doc, line):
    found = re.findall(line, (ENGINE / doc).read_text())
    assert found and set(found) == {ENGINE_VERSION}
