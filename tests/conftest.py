from base64 import b64encode

import pytest
import responses

import interaction
from main import app


def make_basic_auth_header(username, password):
    credentials = b64encode(f"{username}:{password}".encode()).decode()
    return {"Authorization": f"Basic {credentials}"}


@pytest.fixture(autouse=True)
def mock_settings(monkeypatch):
    monkeypatch.setattr(interaction, "UPSTREAM_SERVER", "https://upstream.example.com")
    monkeypatch.setattr(interaction, "THIS_SERVER", "https://proxy.example.com")
    monkeypatch.setattr(interaction, "UPSTREAM_TIMEOUT", (5, 30))


@pytest.fixture
def client():
    app.config["TESTING"] = True
    with app.test_client() as client:
        yield client


@pytest.fixture
def mock_upstream():
    with responses.RequestsMock() as rsps:
        yield rsps
