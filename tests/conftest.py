"""Fixtures for Baltic Marine tests."""

from __future__ import annotations

import json
from pathlib import Path

from homeassistant.const import CONF_LATITUDE, CONF_LONGITUDE, CONF_NAME
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.baltic_marine.const import CONF_ALERT_RADIUS, CONF_RADIUS, DOMAIN

FIXTURES = Path(__file__).parent / "fixtures"
BASE = "https://meri.digitraffic.fi/api/ais/v1"
HOME = {CONF_LATITUDE: 60.15, CONF_LONGITUDE: 24.98}


def load(name: str) -> dict:
    """Load a JSON fixture."""
    return json.loads((FIXTURES / name).read_text())


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Enable custom integrations in all tests."""
    return


@pytest.fixture
def config_entry() -> MockConfigEntry:
    """A config entry for a cottage pier."""
    return MockConfigEntry(
        domain=DOMAIN,
        title="Mökki",
        unique_id="60.1500_24.9800",
        data={CONF_NAME: "Mökki", **HOME, CONF_RADIUS: 10.0, CONF_ALERT_RADIUS: 2.0},
    )


@pytest.fixture
def mock_api(aioclient_mock):
    """Mock Digitraffic endpoints."""
    aioclient_mock.get(f"{BASE}/locations", json=load("locations.json"))
    aioclient_mock.get(f"{BASE}/vessels/230629000", json=load("vessel_230629000.json"))
    aioclient_mock.get(f"{BASE}/vessels/276001000", status=404)
    aioclient_mock.get(f"{BASE}/vessels/265000000", status=404)
    return aioclient_mock
