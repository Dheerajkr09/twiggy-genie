import pytest
from httpx import AsyncClient, ASGITransport
from backend.main import app
import os

@pytest.mark.asyncio
async def test_health_check():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        response = await ac.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}

@pytest.mark.asyncio
async def test_mcp_unauthenticated_no_redirect():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        response = await ac.post("/mcp")
    # Should be 401, not 307 redirect
    assert response.status_code == 401
    assert response.json() == {"detail": "Unauthorized"}

@pytest.mark.asyncio
async def test_root_serving_html():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        response = await ac.get("/")
    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "Twiggy Genie" in response.text

@pytest.mark.asyncio
async def test_spa_fallback():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        response = await ac.get("/some/random/path")
    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "Twiggy Genie" in response.text

@pytest.mark.asyncio
async def test_api_404_not_spa():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        response = await ac.get("/api/invalid")
    assert response.status_code == 404
    assert response.json() == {"detail": "Not Found"}
