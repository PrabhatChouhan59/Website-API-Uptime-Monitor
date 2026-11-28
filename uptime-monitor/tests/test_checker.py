import httpx
import pytest

from app.services.checker import fetch_status


@pytest.mark.asyncio
async def test_fetch_status_returns_up_for_successful_response():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, request=request)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        result = await fetch_status(client, "https://service.test/health")

    assert result.status == "UP"
    assert result.status_code == 200
    assert result.response_time_ms is not None
    assert result.error_message is None


@pytest.mark.asyncio
async def test_fetch_status_returns_down_for_server_error():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, request=request)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        result = await fetch_status(client, "https://service.test/health")

    assert result.status == "DOWN"
    assert result.status_code == 503


@pytest.mark.asyncio
async def test_fetch_status_handles_connection_error():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection failed", request=request)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        result = await fetch_status(client, "https://service.test/health")

    assert result.status == "DOWN"
    assert result.status_code is None
    assert result.error_message == "ConnectError"
