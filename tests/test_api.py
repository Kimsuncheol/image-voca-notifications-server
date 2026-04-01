from __future__ import annotations

from fastapi.testclient import TestClient

from notifications_server.app import app, get_dispatch_service


class StubService:
    def register_device(self, uid, token, platform, app_version):
        class Record:
            token_id = "token-1"
            enabled = True

        return Record()

    def unregister_device(self, uid, token):
        return "token-1"

    def dispatch_due_users(self):
        return {
            "profilesScanned": 1,
            "sent": 1,
            "partial": 0,
            "skipped": 0,
            "failed": 0,
            "reasons": {"sent": 1},
        }


def test_register_device_endpoint():
    app.dependency_overrides[get_dispatch_service] = lambda: StubService()
    client = TestClient(app)

    response = client.post(
        "/v1/devices/register",
        json={"uid": "user-1", "fcmToken": "abc" * 50, "platform": "ios", "appVersion": "1.0.0"},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "registered"
    app.dependency_overrides.clear()


def test_unregister_device_endpoint():
    app.dependency_overrides[get_dispatch_service] = lambda: StubService()
    client = TestClient(app)

    response = client.post(
        "/v1/devices/unregister",
        json={"uid": "user-1", "fcmToken": "abc" * 50},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "unregistered"
    app.dependency_overrides.clear()


def test_internal_dispatch_endpoint_rejects_missing_bearer_token():
    client = TestClient(app)
    response = client.post("/internal/dispatch/due-users")
    assert response.status_code == 401
