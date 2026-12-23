from fastapi.testclient import TestClient


def test_root_endpoint(client: TestClient) -> None:
    response = client.get("/")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "running"
    assert body["version"] == "1.0.0-test"
    assert body["environment"] == "testing"


def test_health_endpoint_healthy(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body == {
        "status": "healthy",
        "database": "connected",
        "version": "1.0.0-test",
        "environment": "testing",
    }


def test_health_endpoint_unhealthy_when_db_down(
    client: TestClient, monkeypatch
) -> None:
    monkeypatch.setattr("app.main.check_db_health", lambda _db: False)
    response = client.get("/health")
    assert response.status_code == 503
    body = response.json()
    assert body["status"] == "unhealthy"
    assert body["database"] == "disconnected"


def test_metrics_endpoint_exposes_prometheus_metrics(client: TestClient) -> None:
    client.get("/health")
    response = client.get("/metrics")
    assert response.status_code == 200
    text = response.text
    assert "http_requests_total" in text
    assert "http_request_duration_seconds" in text
    assert "http_active_connections" in text


def test_simulate_error_returns_500(client: TestClient) -> None:
    response = client.get("/api/v1/simulate-error")
    assert response.status_code == 500
    assert "Simulated internal server error" in response.json()["detail"]
