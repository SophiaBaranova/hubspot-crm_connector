import os
import pytest
from fastapi.testclient import TestClient

# set API_TOKEN env before importing app
os.environ.setdefault("API_TOKEN", "secure-random-token")
os.environ.setdefault("ACCESS_TOKEN", "pat-eu1-1234567-1234-1234-1234-123456789012")

from src.main import app


class DummyClient:
    class ESClientError(Exception):
        pass

    async def create_contact(self, properties):
        class R:
            status_code = 201

        return R()

    async def update_contact_by_email(self, email, properties):
        class R:
            status_code = 200

        return R()


@pytest.fixture(autouse=True)
def patch_client(monkeypatch):
    from src import main
    monkeypatch.setattr(main, "client", DummyClient())


def test_process_event_created(monkeypatch):
    client = TestClient(app)
    headers = {"Authorization": "Bearer secure-random-token"}
    payload = {
        "event_id": "1",
        "data": {"event_type": "SIM/Created"},
        "pb_data": {
            "account_info": {
                "i_account": 123,
                "email": "example@hubspot.com",
                "phone1": "1234567890",
                "firstname": "Jane",
                "lastname": "Doe",
                "assigned_addons": [1],
                "billing_model": "debit_account",
            },
            "sim_info": {"i_sim_card": 999, "imsi": "123456789012345"},
        },
    }

    r = client.post("/process-event", json=payload, headers=headers)
    assert r.status_code == 202


def test_unsupported_method():
    client = TestClient(app)
    r = client.get("/process-event")
    # should return 405 Method Not Allowed or 422 from verify_bearer_token
    assert r.status_code in (405, 401, 422)


def test_rate_limit(monkeypatch):
    # mock client to raise ESClientError with 429
    class MockClient:
        class ESClientError(Exception):
            def __init__(self, msg, status_code=None):
                super().__init__(msg)
                self.status_code = status_code

        async def create_contact(self, properties):
            raise MockClient.ESClientError("rate limited", status_code=429)

    monkeypatch.setattr('src.main.client', MockClient())
    client = TestClient(app)
    headers = {"Authorization": "Bearer secure-random-token"}
    payload = {
        "event_id": "1",
        "data": {"event_type": "SIM/Created"},
        "pb_data": {
            "account_info": {
                "i_account": 123,
                "email": "example@hubspot.com",
                "phone1": "1234567890",
                "firstname": "Jane",
                "lastname": "Doe",
                "assigned_addons": [1],
                "billing_model": "debit_account",
            },
            "sim_info": {"i_sim_card": 999, "imsi": "123456789012345"},
        },
    }
    r = client.post("/process-event", json=payload, headers=headers)
    assert r.status_code == 429


def test_client_4xx(monkeypatch):
    class MockClient:
        class ESClientError(Exception):
            def __init__(self, msg, status_code=None):
                super().__init__(msg)
                self.status_code = status_code

        async def create_contact(self, properties):
            raise MockClient.ESClientError("bad request", status_code=400)

    monkeypatch.setattr('src.main.client', MockClient())
    client = TestClient(app)
    headers = {"Authorization": "Bearer secure-random-token"}
    payload = {
        "event_id": "1",
        "data": {"event_type": "SIM/Created"},
        "pb_data": {
            "account_info": {
                "i_account": 123,
                "email": "example@hubspot.com",
                "phone1": "1234567890",
                "firstname": "Jane",
                "lastname": "Doe",
                "assigned_addons": [1],
                "billing_model": "debit_account",
            },
            "sim_info": {"i_sim_card": 999, "imsi": "123456789012345"},
        },
    }
    r = client.post("/process-event", json=payload, headers=headers)
    assert r.status_code == 400


def test_server_error_and_network(monkeypatch):
    # simulate server error (5xx) by raising ESClientError without status_code
    class MockClient:
        class ESClientError(Exception):
            pass

        async def create_contact(self, properties):
            raise MockClient.ESClientError("server error")

    monkeypatch.setattr('src.main.client', MockClient())
    client = TestClient(app)
    headers = {"Authorization": "Bearer secure-random-token"}
    payload = {
        "event_id": "1",
        "data": {"event_type": "SIM/Created"},
        "pb_data": {
            "account_info": {
                "i_account": 123,
                "email": "example@hubspot.com",
                "phone1": "1234567890",
                "firstname": "Jane",
                "lastname": "Doe",
                "assigned_addons": [1],
                "billing_model": "debit_account",
            },
            "sim_info": {"i_sim_card": 999, "imsi": "123456789012345"},
        },
    }
    r = client.post("/process-event", json=payload, headers=headers)
    assert r.status_code == 503
