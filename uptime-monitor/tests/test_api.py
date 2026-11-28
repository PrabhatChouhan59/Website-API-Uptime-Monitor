import pytest


@pytest.mark.asyncio
async def test_create_and_list_monitor(client):
    response = await client.post(
        "/api/monitors",
        json={
            "name": "Example API",
            "url": "https://example.com/health",
            "check_interval_seconds": 60,
        },
    )

    assert response.status_code == 201
    assert response.json()["name"] == "Example API"
    assert response.json()["current_status"] == "UNKNOWN"

    list_response = await client.get("/api/monitors")
    assert list_response.status_code == 200
    assert len(list_response.json()) == 1


@pytest.mark.asyncio
async def test_monitor_requires_http_or_https_url(client):
    response = await client.post(
        "/api/monitors",
        json={"name": "Bad URL", "url": "ftp://example.com"},
    )

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_duplicate_url_is_rejected(client):
    payload = {"name": "First", "url": "https://example.com"}
    first = await client.post("/api/monitors", json=payload)
    second = await client.post("/api/monitors", json={**payload, "name": "Second"})

    assert first.status_code == 201
    assert second.status_code == 409


@pytest.mark.asyncio
async def test_update_and_delete_monitor(client):
    created = await client.post(
        "/api/monitors",
        json={"name": "Docs", "url": "https://docs.example.com"},
    )
    monitor_id = created.json()["id"]

    updated = await client.patch(
        f"/api/monitors/{monitor_id}",
        json={"is_active": False, "check_interval_seconds": 120},
    )
    assert updated.status_code == 200
    assert updated.json()["is_active"] is False
    assert updated.json()["check_interval_seconds"] == 120

    deleted = await client.delete(f"/api/monitors/{monitor_id}")
    assert deleted.status_code == 204

    missing = await client.get(f"/api/monitors/{monitor_id}")
    assert missing.status_code == 404


@pytest.mark.asyncio
async def test_metrics_are_returned_when_no_checks_exist(client):
    response = await client.get("/api/metrics")

    assert response.status_code == 200
    assert response.json()["total_monitors"] == 0
    assert response.json()["uptime_percentage_last_24_hours"] is None
