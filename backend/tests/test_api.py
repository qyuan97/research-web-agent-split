from fastapi.testclient import TestClient

from app.main import app


def test_health_endpoint_reports_service_name():
    client = TestClient(app)

    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["service"] == "research-web-agent-api"


def test_root_endpoint_reports_api_service_metadata():
    client = TestClient(app)

    response = client.get("/")

    assert response.status_code == 200
    assert response.json()["service"] == "research-web-agent-api"
    assert "/api/jobs" in response.json()["endpoints"]
