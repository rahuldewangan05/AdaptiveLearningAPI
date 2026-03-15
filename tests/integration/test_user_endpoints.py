"""Integration tests for user CRUD endpoints."""

import pytest
import pytest_asyncio
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_create_user(client: AsyncClient):
    response = await client.post(
        "/api/v1/users/",
        json={"email": "test@example.com", "display_name": "Test User"},
    )
    assert response.status_code == 201
    data = response.json()
    assert data["email"] == "test@example.com"
    assert data["display_name"] == "Test User"
    assert data["is_onboarded"] is False
    assert "user_id" in data


@pytest.mark.asyncio
async def test_create_duplicate_user(client: AsyncClient):
    await client.post(
        "/api/v1/users/",
        json={"email": "dup@example.com"},
    )
    response = await client.post(
        "/api/v1/users/",
        json={"email": "dup@example.com"},
    )
    assert response.status_code == 409


@pytest.mark.asyncio
async def test_get_user(client: AsyncClient):
    create_resp = await client.post(
        "/api/v1/users/",
        json={"email": "fetch@example.com"},
    )
    user_id = create_resp.json()["user_id"]

    response = await client.get(f"/api/v1/users/{user_id}")
    assert response.status_code == 200
    assert response.json()["user_id"] == user_id


@pytest.mark.asyncio
async def test_get_nonexistent_user(client: AsyncClient):
    response = await client.get("/api/v1/users/00000000-0000-0000-0000-000000000000")
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_get_user_profile(client: AsyncClient):
    create_resp = await client.post(
        "/api/v1/users/",
        json={"email": "profile@example.com", "display_name": "Profile User"},
    )
    user_id = create_resp.json()["user_id"]

    response = await client.get(f"/api/v1/users/{user_id}/profile")
    assert response.status_code == 200
    data = response.json()
    assert data["topic_strengths"] == {}
    assert data["recent_performance"] == []
